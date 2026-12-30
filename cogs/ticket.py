import discord
from discord.ext import commands
from discord import app_commands
from discord.ui import View, Button
from typing import List

from utils.config_manager import ConfigManager
from utils.db_handlers.ticket_db import TicketDB

TICKET_OPEN_CID = "ticket:open_ticket"


# ------------------------
# BUTTONS & VIEWS
# ------------------------

class CloseConfirmButton(Button):
    def __init__(self, cog, ticket_id: int, opener_id: int):
        super().__init__(label="Confirm Close", style=discord.ButtonStyle.red, custom_id=f"ticket:close_confirm:{ticket_id}")
        self.cog = cog
        self.ticket_id = ticket_id
        self.opener_id = opener_id
        self.custom_id = f"ticket:close_confirm:{ticket_id}"

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.opener_id:
            return await interaction.response.send_message(
                "Only the ticket opener can confirm closing.",
                ephemeral=True
            )

        ticket = self.cog.db.get_ticket_by_id(self.ticket_id)
        if not ticket:
            return await interaction.response.send_message(
                "Ticket not found or already closed.",
                ephemeral=True
            )

        # Reply first: nothing can be sent once the channel is gone
        await interaction.response.send_message("Closing ticket...", ephemeral=True)
        await interaction.channel.delete(reason="Ticket closed")
        self.cog.db.close_ticket(self.ticket_id)


class OpenTicketView(View):
    def __init__(self, cog):
        super().__init__(timeout=None)
        self.cog = cog

        btn = Button(
            label=cog.config.get("panel_button_label", "🎫 Open Ticket"),
            style=discord.ButtonStyle.blurple,
            custom_id=TICKET_OPEN_CID
        )
        btn.callback = self.open_cb
        self.add_item(btn)

    async def open_cb(self, interaction: discord.Interaction):
        await self.cog._create_ticket(interaction)


class ManagementView(View):
    def __init__(self, cog, ticket_id, opener_id):
        super().__init__(timeout=None)
        self.add_item(CloseConfirmButton(cog, ticket_id, opener_id))


# ------------------------
# COG
# ------------------------

class Ticket(commands.Cog):
    ticket_grp = app_commands.Group(name="ticket", description="Support tickets", guild_only=True)
    staff_grp = app_commands.Group(name="ticket-staff", description="Ticket staff tools", guild_only=True, default_permissions=discord.Permissions(manage_channels=True))

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.config_manager = ConfigManager("config.json")
        self.config = self.config_manager.load_config().get("ticket", {})
        self.db = TicketDB()

        # IDs may be written as numbers or strings in config.json
        self.admin_roles = {str(r) for r in self.config.get("staff_roles", [])}
        self._creating = set()  # user IDs with a ticket channel being made

        # persistent views (IMPORTANT)
        self.bot.add_view(OpenTicketView(self))

        for ticket in self.db.get_all_open_tickets():
            self.bot.add_view(
                ManagementView(self, ticket["ticket_id"], ticket["owner_id"])
            )

    # ------------------------
    # STAFF CHECK
    # ------------------------

    async def check_staff(self, interaction: discord.Interaction):
        user_roles = {str(r.id) for r in interaction.user.roles}
        return bool(user_roles.intersection(self.admin_roles)) or interaction.user.guild_permissions.administrator

    @commands.Cog.listener()
    async def on_guild_channel_delete(self, channel):
        # A manually deleted ticket would otherwise block its opener forever
        ticket = self.db.get_ticket_by_channel(channel.id)
        if ticket:
            self.db.close_ticket(ticket["ticket_id"])

    # ------------------------
    # CREATE TICKET
    # ------------------------

    async def _create_ticket(self, interaction: discord.Interaction):
        is_staff = await self.check_staff(interaction)

        if interaction.user.id in self._creating:
            return await interaction.response.send_message(
                "Your ticket is already being created.",
                ephemeral=True
            )

        if not is_staff:
            existing = self.db.get_user_open_ticket(
                interaction.guild.id,
                interaction.user.id
            )
            if existing:
                return await interaction.response.send_message(
                    "You already have an open ticket.",
                    ephemeral=True
                )

        category = discord.utils.get(
            interaction.guild.categories,
            id=self.config.get("category_id")
        )

        if not category:
            return await interaction.response.send_message(
                "Ticket category not configured.",
                ephemeral=True
            )

        # Set permissions as part of creation so the channel is never briefly public
        allow = discord.PermissionOverwrite(read_messages=True, send_messages=True)
        overwrites = {
            interaction.guild.default_role: discord.PermissionOverwrite(read_messages=False),
            interaction.guild.me: allow,
            interaction.user: allow,
        }
        for rid in self.admin_roles:
            role = interaction.guild.get_role(int(rid))
            if role:
                overwrites[role] = allow

        # Channel creation can be slow, so acknowledge the click first
        await interaction.response.defer(ephemeral=True)
        self._creating.add(interaction.user.id)
        try:
            channel = await interaction.guild.create_text_channel(
                name=f"ticket-{interaction.user.display_name}",
                category=category,
                overwrites=overwrites
            )
        except discord.HTTPException:
            self._creating.discard(interaction.user.id)
            return await interaction.followup.send(
                "I couldn't create the ticket channel. Please tell a staff member.",
                ephemeral=True
            )

        ticket_id = self.db.create_ticket(
            interaction.guild.id,
            channel.id,
            interaction.user.id
        )
        self._creating.discard(interaction.user.id)

        embed = discord.Embed(
            title="Support Ticket",
            description="Describe your issue.",
            color=discord.Color.blue()
        )

        await channel.send(embed=embed, view=ManagementView(self, ticket_id, interaction.user.id))

        await interaction.followup.send(
            f"Ticket created: {channel.mention}",
            ephemeral=True
        )

    # ------------------------
    # COMMANDS
    # ------------------------

    @ticket_grp.command(name="create", description="Create a ticket")
    async def ticket_cmd(self, interaction: discord.Interaction):
        await self._create_ticket(interaction)

    @staff_grp.command(name="panel", description="Post ticket panel")
    async def ticket_button_cmd(self, interaction: discord.Interaction):
        panel = interaction.guild.get_channel(self.config.get("panel_channel_id"))

        if not panel:
            return await interaction.response.send_message(
                "Panel channel not found.",
                ephemeral=True
            )

        embed = discord.Embed(
            title="Open a Ticket",
            description="Click below to open a ticket.",
            color=discord.Color.green()
        )

        await panel.send(embed=embed, view=OpenTicketView(self))

        await interaction.response.send_message("Panel posted.", ephemeral=True)

    # ------------------------
    # ADD MEMBERS (MULTI)
    # ------------------------

    @ticket_grp.command(name="add", description="Add member to ticket")
    @app_commands.describe(member="Member to add")
    async def ticket_add(
        self,
        interaction: discord.Interaction,
        member: discord.Member
    ):
        ticket = self.db.get_ticket_by_channel(interaction.channel.id)

        if not ticket:
            return await interaction.response.send_message(
                "Not a ticket channel.",
                ephemeral=True
            )

        if interaction.user.id != ticket["owner_id"] and not await self.check_staff(interaction):
            return await interaction.response.send_message(
                "No permission.",
                ephemeral=True
            )

        await interaction.channel.set_permissions(
            member,
            read_messages=True,
            send_messages=True
        )
        self.db.add_member(ticket["ticket_id"], member.id)

        await interaction.response.send_message(
            f"Added: {member.mention}",
            ephemeral=True
        )

    # ------------------------
    # REMOVE MEMBERS (MULTI)
    # ------------------------

    @ticket_grp.command(name="remove", description="Remove member from ticket")
    @app_commands.describe(member="Member to remove")
    async def ticket_remove(
        self,
        interaction: discord.Interaction,
        member: discord.Member
    ):
        ticket = self.db.get_ticket_by_channel(interaction.channel.id)

        if not ticket:
            return await interaction.response.send_message(
                "Not a ticket channel.",
                ephemeral=True
            )

        if interaction.user.id != ticket["owner_id"] and not await self.check_staff(interaction):
            return await interaction.response.send_message(
                "No permission.",
                ephemeral=True
            )

        await interaction.channel.set_permissions(member, overwrite=None)
        self.db.remove_member(ticket["ticket_id"], member.id)

        await interaction.response.send_message(
            f"Removed: {member.mention}",
            ephemeral=True
        )

    # ------------------------
    # REQUEST CLOSE
    # ------------------------

    @staff_grp.command(name="request-close", description="Request ticket close (staff)")
    async def requestclose(self, interaction: discord.Interaction):

        ticket = self.db.get_ticket_by_channel(interaction.channel.id)
        if not ticket:
            return await interaction.response.send_message(
                "Not a ticket.",
                ephemeral=True
            )

        owner = interaction.guild.get_member(ticket["owner_id"])

        if not owner:
            return await interaction.response.send_message(
                "The ticket opener has left the server, so they can't confirm. Delete the channel manually.",
                ephemeral=True
            )

        embed = discord.Embed(
            title="Close Request",
            description=f"Hey {owner.mention}! Are you ready for me to close this ticket?",
            color=discord.Color.orange()
        )

        await interaction.channel.send(
            content=owner.mention,
            embed=embed,
            view=ManagementView(self, ticket["ticket_id"], ticket["owner_id"])
        )

        await interaction.response.send_message("Request sent.", ephemeral=True)


# ------------------------
# SETUP
# ------------------------

async def setup(bot: commands.Bot):
    await bot.add_cog(Ticket(bot))