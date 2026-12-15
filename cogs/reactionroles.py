"""Reaction roles: react to a bound message to get a role, remove the reaction to lose it.

/reactionrole add    message:<link or id> emoji:<emoji> role:<role>
/reactionrole remove message:<link or id> emoji:<emoji>
/reactionrole list
"""
import logging
import re

import discord
from discord import app_commands
from discord.ext import commands

from utils.db_handlers.reactionroles_db import ReactionRolesDB

log = logging.getLogger(__name__)

MESSAGE_LINK = re.compile(r"discord(?:app)?\.com/channels/(\d+)/(\d+)/(\d+)")

# A role with any of these can't be handed out by a reaction, so a leaked/over-trusted message can't hand out staff powers.
RISKY_PERMISSIONS = (
    "administrator", "manage_guild", "manage_roles", "manage_channels",
    "manage_webhooks", "kick_members", "ban_members",
)


def emoji_key(emoji) -> str:
    """What we match on: the id for a custom emoji, otherwise the character (without the variation selector)."""
    return str(emoji.id) if getattr(emoji, "id", None) else (emoji.name or "").replace("\ufe0f", "")


def parse_message_ref(text: str, default_channel_id):
    """'https://discord.com/channels/G/C/M' -> (G, C, M); a bare message id -> (None, default_channel_id, M); else None."""
    text = text.strip()
    found = MESSAGE_LINK.search(text)
    if found:
        return tuple(int(part) for part in found.groups())
    if text.isdigit() and default_channel_id:
        return None, int(default_channel_id), int(text)
    return None


def risky_permissions(role) -> list:
    return [name.replace("_", " ") for name in RISKY_PERMISSIONS if getattr(role.permissions, name, False)]


class ReactionRoles(commands.Cog):
    reactionrole = app_commands.Group(
        name="reactionrole",
        description="Give a role when someone reacts to a message, and take it back when they un-react",
        guild_only=True,
        default_permissions=discord.Permissions(manage_roles=True),
    )

    def __init__(self, bot, db=None):
        self.bot = bot
        self.db = db or ReactionRolesDB()
        self._bound = self.db.message_ids()   # messages with a binding, so ordinary reactions cost nothing

    # ------------------------------------------------------------------ commands
    async def _find_message(self, interaction, text):
        ref = parse_message_ref(text, interaction.channel_id)
        if ref is None:
            return None, "Give me a message link (right-click the message, Copy Message Link) or a message ID from this channel."
        guild_id, channel_id, message_id = ref
        if guild_id is not None and guild_id != interaction.guild.id:
            return None, "That message is in a different server."
        channel = interaction.guild.get_channel_or_thread(channel_id)
        try:
            if channel is None:
                channel = await interaction.guild.fetch_channel(channel_id)
            return await channel.fetch_message(message_id), None
        except discord.NotFound:
            return None, "I couldn't find that message."
        except discord.Forbidden:
            return None, "I can't see that channel or its message history."

    def _check_role(self, interaction, role):
        guild = interaction.guild
        if not interaction.user.guild_permissions.manage_roles:
            return "You need the Manage Roles permission to do this."
        if role.is_default() or role.managed:
            return "That role can't be given out by hand (@everyone, bot and integration roles)."
        if role.position >= guild.me.top_role.position:
            return f"I can't give {role.mention} out: it's at or above my highest role. Move my role above it in Server Settings, Roles."
        if interaction.user.id != guild.owner_id and role.position >= interaction.user.top_role.position:
            return f"{role.mention} is at or above your highest role, so you can't hand it out."
        risky = risky_permissions(role)
        if risky:
            return f"{role.mention} has powerful permissions ({', '.join(risky)}), so I won't give it out through reactions."
        return None

    @reactionrole.command(name="add", description="Make an emoji on a message give (and un-reacting remove) a role")
    @app_commands.describe(message="Message link (or message ID, if it's in this channel)",
                           emoji="The emoji people react with",
                           role="The role to give")
    async def add(self, interaction: discord.Interaction, message: str, emoji: str, role: discord.Role):
        problem = self._check_role(interaction, role)
        if problem:
            return await interaction.response.send_message(problem, ephemeral=True)
        await interaction.response.defer(ephemeral=True)
        target, problem = await self._find_message(interaction, message)
        if problem:
            return await interaction.followup.send(problem, ephemeral=True)
        partial = discord.PartialEmoji.from_str(emoji.strip())
        try:
            await target.add_reaction(partial)   # also proves the emoji works, and gives people something to click
        except discord.Forbidden:
            return await interaction.followup.send("I need View Channel, Read Message History and Add Reactions there.", ephemeral=True)
        except discord.HTTPException:
            return await interaction.followup.send("I couldn't react with that. Use a normal emoji, or a custom one from this server.", ephemeral=True)
        self.db.set(interaction.guild.id, target.channel.id, target.id, emoji_key(partial), str(partial), role.id)
        self._bound.add(target.id)
        await interaction.followup.send(
            f"Done. Reacting with {partial} on [that message]({target.jump_url}) gives {role.mention}, and removing the reaction takes it away.",
            ephemeral=True, allowed_mentions=discord.AllowedMentions.none(),
        )

    @reactionrole.command(name="remove", description="Stop an emoji on a message giving its role")
    @app_commands.describe(message="Message link (or message ID, if it's in this channel)", emoji="The emoji to unbind")
    async def remove(self, interaction: discord.Interaction, message: str, emoji: str):
        if not interaction.user.guild_permissions.manage_roles:
            return await interaction.response.send_message("You need the Manage Roles permission to do this.", ephemeral=True)
        await interaction.response.defer(ephemeral=True)
        target, problem = await self._find_message(interaction, message)
        if problem:
            return await interaction.followup.send(problem, ephemeral=True)
        partial = discord.PartialEmoji.from_str(emoji.strip())
        if not self.db.remove(target.id, emoji_key(partial)):
            return await interaction.followup.send("That emoji isn't set up on that message.", ephemeral=True)
        self._bound = self.db.message_ids()
        try:
            await target.remove_reaction(partial, interaction.guild.me)
        except discord.HTTPException:
            pass
        await interaction.followup.send(f"{partial} no longer gives a role on that message. People who already have the role keep it.", ephemeral=True)

    @reactionrole.command(name="list", description="Show this server's reaction roles")
    async def list_(self, interaction: discord.Interaction):
        if not interaction.user.guild_permissions.manage_roles:
            return await interaction.response.send_message("You need the Manage Roles permission to do this.", ephemeral=True)
        rows = self.db.for_guild(interaction.guild.id)
        if not rows:
            return await interaction.response.send_message("No reaction roles yet. Set one up with `/reactionrole add`.", ephemeral=True)
        lines = []
        for row in rows:
            role = interaction.guild.get_role(int(row["role_id"]))
            url = f"https://discord.com/channels/{row['guild_id']}/{row['channel_id']}/{row['message_id']}"
            lines.append(f"{row['display']} → {role.mention if role else '*deleted role*'} · [message]({url})")
        text, shown = "", 0
        for line in lines:
            if len(text) + len(line) > 3800:
                break
            text += line + "\n"
            shown += 1
        if shown < len(lines):
            text += f"…and {len(lines) - shown} more"
        await interaction.response.send_message(
            embed=discord.Embed(title="Reaction roles", description=text, color=discord.Color.blurple()),
            ephemeral=True,
        )

    # ------------------------------------------------------------------ the hook
    async def _apply(self, payload, adding: bool):
        if payload.guild_id is None or payload.message_id not in self._bound:
            return
        if self.bot.user and payload.user_id == self.bot.user.id:
            return
        row = self.db.get(payload.message_id, emoji_key(payload.emoji))
        if row is None:
            return
        guild = self.bot.get_guild(payload.guild_id)
        if guild is None:
            return
        role = guild.get_role(int(row["role_id"]))
        if role is None:
            self.db.remove(payload.message_id, row["emoji"])
            self._bound = self.db.message_ids()
            return
        member = (payload.member if adding else None) or guild.get_member(payload.user_id)
        if member is None:
            try:
                member = await guild.fetch_member(payload.user_id)
            except discord.HTTPException:
                return
        if member.bot:
            return
        try:
            if adding and role not in member.roles:
                await member.add_roles(role, reason="Reaction role")
            elif not adding and role in member.roles:
                await member.remove_roles(role, reason="Reaction role removed")
        except discord.Forbidden:
            log.warning("Can't change %s for %s: my role is below it, or I lack Manage Roles", role, member)
        except discord.HTTPException:
            log.exception("Reaction role update failed for %s", member)

    @commands.Cog.listener()
    async def on_raw_reaction_add(self, payload):
        await self._apply(payload, True)

    @commands.Cog.listener()
    async def on_raw_reaction_remove(self, payload):
        await self._apply(payload, False)

    @commands.Cog.listener()
    async def on_raw_message_delete(self, payload):
        if payload.message_id in self._bound:
            self.db.remove_message(payload.message_id)
            self._bound.discard(payload.message_id)

    @commands.Cog.listener()
    async def on_raw_bulk_message_delete(self, payload):
        for message_id in payload.message_ids & self._bound:
            self.db.remove_message(message_id)
            self._bound.discard(message_id)

    @commands.Cog.listener()
    async def on_guild_role_delete(self, role):
        self.db.remove_role(role.id)
        self._bound = self.db.message_ids()


async def setup(bot):
    await bot.add_cog(ReactionRoles(bot))
