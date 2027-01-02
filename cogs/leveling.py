import discord
from discord.ext import commands
from discord import app_commands, Embed
from utils.db_handlers.leveling_db import LevelingDB
from utils.config_manager import ConfigManager
import json
import random
import time

class Leveling(commands.Cog):
    admin_grp = app_commands.Group(name="level-admin", description="Manage member levels and XP", guild_only=True, default_permissions=discord.Permissions(manage_guild=True))

    def __init__(self, bot):
        self.bot = bot
        self.db = LevelingDB()
        self._last_xp: dict[tuple[int, int], float] = {}
        self.config = ConfigManager('config.json').load_config().get('leveling', {})

    # -------------------------
    # Permission check helper
    # -------------------------

    # -------------------------
    # Level calculation
    # -------------------------
    def calculate_xp_needed(self, level: int) -> int:
        return 75 + 100 * (level - 1)

    # -------------------------
    # Add XP and handle level up
    # -------------------------
    async def process_message_for_leveling(self, message: discord.Message):
        if message.author.bot or not self.config.get('enabled', True):
            return

        xp_cfg = self.config.get("xp_gain", {})
        if not xp_cfg.get("enabled", True):
            return

        # one award a minute, so spamming doesn't earn levels
        key = (message.guild.id, message.author.id)
        if time.monotonic() - self._last_xp.get(key, float("-inf")) < xp_cfg.get("cooldown_seconds", 60):
            return
        self._last_xp[key] = time.monotonic()

        xp = random.randint(xp_cfg.get("min_xp", 10), xp_cfg.get("max_xp", 20))
        level_up, new_level = await self.update_user_level(message.author.id, message.guild.id, xp)

        # Level up notification
        if level_up and self.config.get("level_up", {}).get("enabled", True):
            msg_template = self.config["level_up"].get("message", "{user} leveled up to {level}!")
            ch_id = self.config["level_up"].get("channel_id")
            channel = self.bot.get_channel(int(ch_id)) if ch_id else message.channel
            await channel.send(msg_template.format(user=message.author.mention, level=new_level))

            # Assign level role if configured
            roles_cfg = self.config.get("level_roles", {})
            role_id = roles_cfg.get(str(new_level))
            if role_id:
                role = message.guild.get_role(int(role_id))
                if role:
                    await message.author.add_roles(role)

    async def update_user_level(self, user_id: int, guild_id: int, xp_to_add: int = 0):
        """Adds XP and calculates level up using SQL backend"""
        data = await self.db.get_user(guild_id, user_id)
        if not data:
            level = 1
            xp = 0
            await self.db.create_user(guild_id, user_id)
        else:
            level = data['level']
            xp = data['xp']

        previous_level = level
        previous_xp = xp
        xp += xp_to_add
        leveled_up = False

        while xp >= (needed := self.calculate_xp_needed(level)):
            xp -= needed
            level += 1
            leveled_up = True

        await self.db.set_user(guild_id, user_id, xp, level)
        analytics_cog = self.bot.get_cog("Analytics")
        if analytics_cog:
            analytics_cog.db.queue_event("level_progress_updated", ({
                "guild_id": str(guild_id),
                "user_id": str(user_id),
                "previous_level": previous_level,
                "previous_xp": previous_xp,
                "level": level,
                "xp": xp,
                "xp_delta": xp_to_add,
                "leveled_up": leveled_up,
            },))
        return leveled_up, level

    # -------------------------
    # Commands
    # -------------------------
    @app_commands.command(name="level", description="Check the level and XP of a user.")
    async def level(self, interaction: discord.Interaction, member: discord.Member = None):

        member = member or interaction.user
        data = await self.db.get_user(interaction.guild.id, member.id)
        if not data:
            return await interaction.response.send_message(f"{member.display_name} hasn't earned XP yet!", ephemeral=True)

        level = data['level']
        xp = data['xp']
        xp_needed = self.calculate_xp_needed(level)
        progress = (xp / xp_needed) * 100

        embed = Embed(title=f"{member.display_name}'s Level Stats", color=discord.Color.green())
        embed.add_field(name="Level", value=str(level))
        embed.add_field(name="XP", value=f"{xp} / {xp_needed}")
        embed.add_field(name="Progress", value=f"{progress:.1f}%")
        embed.set_thumbnail(url=member.display_avatar.url)

        await interaction.response.send_message(embed=embed)

    async def _sync_leaderboard(self, guild: discord.Guild):
        """Push full leaderboard to Upstash so the website can display it."""
        try:
            from utils.arcade.store import cmd
            rows = await self.db.get_full_leaderboard(guild.id)
            out = []
            rank = 0
            for row in rows:
                uid = str(row["user_id"])
                member = guild.get_member(int(uid))
                if not member:
                    continue  # skip users no longer in the server
                rank += 1
                name = member.display_name
                avatar = str(member.display_avatar.replace(size=128).url)
                out.append({"rank": rank, "userId": uid, "name": name, "avatar": avatar,
                            "level": int(row["level"]), "xp": int(row["xp"])})
            payload = {"guildId": str(guild.id), "guildName": guild.name,
                       "updatedAt": int(time.time()), "rows": out}
            data = json.dumps(payload)
            cmd("SET", f"site:leaderboard:{guild.id}", data)
            cmd("SET", "site:leaderboard", data)
        except Exception:
            pass  # leaderboard page will show last synced snapshot

    @app_commands.command(name="leaderboard", description="Check the server's leaderboard.")
    async def leaderboard(self, interaction: discord.Interaction):
        await interaction.response.defer()
        top = await self.db.get_leaderboard(interaction.guild.id, limit=50)
        if not top:
            return await interaction.followup.send("No data found.", ephemeral=True)

        embed = Embed(title=f"🏆 {interaction.guild.name} Leaderboard", color=discord.Color.gold())
        medals = {1: "🥇", 2: "🥈", 3: "🥉"}
        lines = []
        position = 1
        for row in top:
            uid = str(row['user_id'])
            member = interaction.guild.get_member(int(uid))
            if not member:
                continue
            mark = medals.get(position, f"`#{position:>2}`")
            lines.append(f"{mark}  **{member.display_name}**\n​   Level {row['level']} • {row['xp']:,} XP")
            position += 1
            if position > 10:
                break
        embed.description = "\n".join(lines) if lines else "No data found."
        if interaction.guild.icon:
            embed.set_thumbnail(url=interaction.guild.icon.url)
        embed.set_footer(text="Full leaderboard on theden.rens.place")

        view = discord.ui.View()
        view.add_item(discord.ui.Button(label="Full leaderboard", url="https://theden.rens.place/leaderboard"))
        await interaction.followup.send(embed=embed, view=view)

        # sync full leaderboard for the website (best effort)
        try:
            await self._sync_leaderboard(interaction.guild)
        except Exception:
            pass

    # -------------------------
    # Admin Commands
    # -------------------------
    @admin_grp.command(name="set", description="Set a user's level.")
    async def setlevel(self, interaction: discord.Interaction, member: discord.Member, level: int):
        if level < 1:
            return await interaction.response.send_message("Level must be at least 1.", ephemeral=True)

        await self.db.set_user(interaction.guild.id, member.id, xp=0, level=level)
        await interaction.response.send_message(f"Set {member.mention}'s level to {level}.")

    @admin_grp.command(name="add-xp", description="Add XP to a user.")
    async def addxp(self, interaction: discord.Interaction, member: discord.Member, amount: int):
        await self.update_user_level(member.id, interaction.guild.id, amount)
        await interaction.response.send_message(f"Gave {amount} XP to {member.mention}.")

    @admin_grp.command(name="remove-xp", description="Remove XP from a user.")
    async def removexp(self, interaction: discord.Interaction, member: discord.Member, amount: int):
        await self.update_user_level(member.id, interaction.guild.id, -amount)
        await interaction.response.send_message(f"Removed {amount} XP from {member.mention}.")

    @admin_grp.command(name="grant", description="Grant levels to a user.")
    async def grantlevel(self, interaction: discord.Interaction, member: discord.Member, amount: int):
        data = await self.db.get_user(interaction.guild.id, member.id)
        level = data['level'] if data else 1
        new_level = level + amount
        await self.db.set_user(interaction.guild.id, member.id, xp=0, level=new_level)
        await interaction.response.send_message(f"Granted {amount} levels to {member.mention}.")

    @admin_grp.command(name="revoke", description="Revoke levels from a user.")
    async def revokelevel(self, interaction: discord.Interaction, member: discord.Member, amount: int):
        data = await self.db.get_user(interaction.guild.id, member.id)
        if not data:
            return await interaction.response.send_message("User data not found.", ephemeral=True)
        new_level = max(1, data['level'] - amount)
        await self.db.set_user(interaction.guild.id, member.id, xp=0, level=new_level)
        await interaction.response.send_message(f"Revoked {amount} levels from {member.mention}.")

async def setup(bot):
    await bot.add_cog(Leveling(bot))