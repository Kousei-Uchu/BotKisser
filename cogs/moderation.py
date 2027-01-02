"""
moderation.py
-------------
Discord moderation cog.  All persistence is handled via ModerationDB (SQLite).
"""

import asyncio
import datetime

import discord
from discord import app_commands
from discord.ext import commands, tasks

from utils.sql_handler import SQLHandler
from utils.db_handlers.moderation_db import ModerationDB
from utils.config_manager import ConfigManager


# --------------------------------------------------------------------------- #
#  Utility                                                                      #
# --------------------------------------------------------------------------- #

MAX_TIMEOUT = 28 * 24 * 60 * 60


def parse_time(time_str: str) -> int:
    """Parse a time string like 1d, 2h, 30m into seconds."""
    if not time_str:
        return 0

    units = {
        's': 1,
        'm': 60,
        'h': 60 * 60,
        'd': 24 * 60 * 60,
        'w': 7 * 24 * 60 * 60,
    }

    try:
        num = int(time_str[:-1])
        unit = time_str[-1].lower()
        if unit not in units:
            raise ValueError
        return num * units[unit]
    except (ValueError, IndexError):
        raise ValueError(f"Invalid time format: {time_str}. Use format like 1h, 30m, 2d")


# --------------------------------------------------------------------------- #
#  Cog                                                                          #
# --------------------------------------------------------------------------- #

class Moderation(commands.Cog):
    voice_grp = app_commands.Group(name="voice", description="Voice moderation", guild_only=True, default_permissions=discord.Permissions(deafen_members=True))
    crisis_grp = app_commands.Group(name="crisis", description="Crisis channel", guild_only=True, default_permissions=discord.Permissions(moderate_members=True))
    note_grp = app_commands.Group(name="note", description="Staff notes about members", guild_only=True, default_permissions=discord.Permissions(moderate_members=True))
    warnings_grp = app_commands.Group(name="warnings", description="Member warnings", guild_only=True, default_permissions=discord.Permissions(moderate_members=True))
    case_grp = app_commands.Group(name="case", description="Moderation cases and history", guild_only=True, default_permissions=discord.Permissions(moderate_members=True))
    channel_grp = app_commands.Group(name="channel", description="Lock and unlock channels", guild_only=True, default_permissions=discord.Permissions(manage_channels=True))

    def __init__(self, bot):
        self._retry_after: dict[int, float] = {}
        self.bot = bot

        # ── persistence ──────────────────────────────────────────────────── #
        self.sql = SQLHandler("data/bot.db")
        self.db  = ModerationDB(self.sql)

        # ── config ───────────────────────────────────────────────────────── #
        self.config_manager = ConfigManager('config.json')
        self.config = self.config_manager.load_config().get('moderation', {})

        # ── command permission matrix ─────────────────────────────────────── #

        # ── background task ───────────────────────────────────────────────── #
        self._timed_loop.start()

    # ---------------------------------------------------------------------- #
    #  Config helpers                                                          #
    # ---------------------------------------------------------------------- #



    async def can_moderate_member(self, interaction: discord.Interaction, member: discord.Member) -> bool:
        """Role-hierarchy check; allows self-moderation and ignores the muted role."""
        muted_role_id = self.config.get('mute_role')
        muted_role = interaction.guild.get_role(muted_role_id) if muted_role_id else None

        def top_role_excluding_muted(m):
            roles = [r for r in m.roles if r != muted_role]
            if not roles:
                return m.top_role  # fallback — handles @everyone-only members safely
            return sorted(roles, key=lambda r: r.position, reverse=True)[0]

        if interaction.user == member:
            return True

        user_top   = top_role_excluding_muted(interaction.user)
        member_top = top_role_excluding_muted(member)

        return user_top > member_top

    # ---------------------------------------------------------------------- #
    #  Background loop – timed actions                                        #
    # ---------------------------------------------------------------------- #

    async def _remove_legacy_mute(self, member):
        """Members muted before timeouts may still hold the old muted role."""
        role_id = self.config.get('mute_role')
        role = member.guild.get_role(int(role_id)) if role_id else None
        if role and role in member.roles:
            await member.remove_roles(role)

    @staticmethod
    def _bot_can_remove(guild, member, permission: str) -> bool:
        """Checked before messaging someone, so nobody is told about a removal that then fails."""
        me = guild.me
        return (member.id != guild.owner_id and getattr(me.guild_permissions, permission)
                and me.top_role > member.top_role)

    @commands.Cog.listener()
    async def on_member_unban(self, guild, user):
        # covers unbans made outside the bot, so an old timer can't lift a later ban
        self.db.clear_timed_actions(guild.id, user.id, "ban")

    @tasks.loop(seconds=30)
    async def _timed_loop(self):
        now = datetime.datetime.utcnow().timestamp()
        expired = self.db.get_expired_actions(now)

        for action in expired:
            if self._retry_after.get(action["id"], 0) > now:
                continue
            guild = self.bot.get_guild(action["guild_id"])
            if not guild:
                # Could be a temporary outage, so keep it for a later pass
                continue

            user_id      = action["user_id"]
            action_type  = action["type"]

            try:
                if action_type == 'ban' and user_id:
                    await guild.unban(discord.Object(id=user_id))

                elif action_type == 'mute' and user_id:
                    member = guild.get_member(user_id)
                    if member:
                        await self._remove_legacy_mute(member)
                        try:
                            await member.send(
                                self.config['unmute_message'].format(reason='Time expired')
                            )
                        except (discord.HTTPException, KeyError):
                            pass

                elif action_type == 'temprole' and user_id:
                    member = guild.get_member(user_id)
                    role   = guild.get_role(action["role_id"])
                    if member and role:
                        await member.remove_roles(role)

                elif action_type == 'unlock_ch':
                    channel = guild.get_channel(action["channel_id"])
                    if channel:
                        await self._unlock_text_channel(channel)

            except discord.NotFound:
                pass  # already unbanned, or the member, role or channel has gone
            except Exception as e:
                # keep it and try again later, so a temporary problem can't make a ban permanent
                print(f"[timed_loop] Will retry action id={action['id']} in 10 minutes: {e}")
                self._retry_after[action["id"]] = now + 600
                continue

            self._retry_after.pop(action["id"], None)
            self.db.delete_timed_action(action["id"])

    @_timed_loop.before_loop
    async def _before_timed_loop(self):
        # Guilds aren't cached until the bot is ready
        await self.bot.wait_until_ready()

    # ---------------------------------------------------------------------- #
    #  Member join – restore persisted roles                                  #
    # ---------------------------------------------------------------------- #

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        gid = str(member.guild.id)
        uid = str(member.id)
        for role_id in self.db.get_persisted_roles(gid, uid):
            role = member.guild.get_role(role_id)
            if role:
                await member.add_roles(role)

    # ---------------------------------------------------------------------- #
    #  Logging helper                                                          #
    # ---------------------------------------------------------------------- #

    async def log(self, interaction: discord.Interaction, action: str, target,
                  reason: str = None, duration: str = None) -> int:
        gid = str(interaction.guild.id)

        if isinstance(target, (discord.Member, discord.User)):
            user_id = target.id
        elif isinstance(target, discord.Object):
            user_id = target.id
        else:
            try:
                user_id = int(target)
            except (ValueError, TypeError):
                user_id = None

        case_id = self.db.add_modlog(
            guild_id=gid,
            action=action,
            user_id=user_id,
            moderator_id=interaction.user.id,
            reason=reason,
            duration=duration,
        )

        embed = discord.Embed(
            title=f"Moderation Log: Case #{case_id}",
            description=f"Action: {action}",
            color=discord.Color.blue(),
            timestamp=datetime.datetime.utcnow(),
        )
        embed.add_field(name="Moderator", value=interaction.user.mention, inline=False)
        embed.add_field(name="Target",    value=f"<@{user_id}>" if user_id else "Server-wide", inline=False)
        embed.add_field(name="Reason",    value=reason or "No reason provided", inline=False)
        embed.add_field(name="Duration",  value=duration or "N/A", inline=False)
        embed.add_field(name="Timestamp", value=datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"), inline=False)

        log_channel_id = self.config.get("mod_log_channel_id")
        if log_channel_id:
            log_channel = interaction.guild.get_channel(log_channel_id)
            if log_channel:
                await log_channel.send(embed=embed)
            else:
                print(f"[log] Log channel {log_channel_id} not found.")
        else:
            print("[log] mod_log_channel_id not set in config.")

        return case_id

    # ====================================================================== #
    #  COMMANDS                                                                #
    # ====================================================================== #

    @app_commands.default_permissions(manage_messages=True)
    @app_commands.guild_only()
    @app_commands.command(name="clean", description="Clean up the bot's responses")
    @app_commands.describe(amount="Number of messages to clean (default 10)")
    async def clean(self, interaction: discord.Interaction, amount: int = 10):

        await interaction.response.defer(ephemeral=True)

        def is_bot(m):
            return m.author == self.bot.user

        # Pass amount directly so we don't purge more than requested
        deleted = await interaction.channel.purge(limit=amount, check=is_bot)

        msg = await interaction.followup.send(
            self.config.get('clean_message', f"Deleted {len(deleted)} messages."),
            ephemeral=True,
            wait=True,  # without this send() returns None and delete() crashes
        )
        await asyncio.sleep(5)
        await msg.delete()

    @voice_grp.command(name="deafen", description="Deafen a member in voice channel")
    @app_commands.describe(member="Member to deafen")
    async def deafen(self, interaction: discord.Interaction, member: discord.Member):
        if not await self.can_moderate_member(interaction, member):
            return await interaction.response.send_message("You cannot moderate this member as they are higher ranked.")
        await member.edit(deafen=True)
        await interaction.response.send_message(f"🔇 Deafened {member.mention}")

    @voice_grp.command(name="undeafen", description="Undeafen a member in voice channel")
    @app_commands.describe(member="Member to undeafen")
    async def undeafen(self, interaction: discord.Interaction, member: discord.Member):
        if not await self.can_moderate_member(interaction, member):
            return await interaction.response.send_message("You cannot moderate this member as they are higher ranked.")
        await member.edit(deafen=False)
        await interaction.response.send_message(f"🔊 Undeafened {member.mention}")

    @crisis_grp.command(name="start", description="Put a member in the Crisis Channel")
    @app_commands.describe(member="Member in crisis")
    async def crisis(self, interaction: discord.Interaction, member: discord.Member):
        if not await self.can_moderate_member(interaction, member):
            return await interaction.response.send_message("You cannot moderate this member as they are higher ranked.", ephemeral=True)
        role = interaction.guild.get_role(1329393692657582141)
        await member.add_roles(role)
        await interaction.response.send_message(f"{member.mention} has been locked to crisis channel")

    @crisis_grp.command(name="end", description="Allow a member to move from Crisis Channel")
    @app_commands.describe(member="Member to remove from crisis")
    async def crisis_end(self, interaction: discord.Interaction, member: discord.Member):
        role = interaction.guild.get_role(1329393692657582141)
        await member.remove_roles(role)
        await interaction.response.send_message(f"{member.mention} has been unlocked from crisis channel")

    @app_commands.default_permissions(kick_members=True)
    @app_commands.guild_only()
    @app_commands.command(name="kick", description="Kick a member from the server")
    @app_commands.describe(member="Member to kick", reason="Reason for kick")
    async def kick(self, interaction: discord.Interaction,
                   member: discord.Member,
                   reason: str = "No reason provided"):
        if not await self.can_moderate_member(interaction, member):
            return await interaction.response.send_message("You cannot moderate this member as they are higher ranked.")

        if not self._bot_can_remove(interaction.guild, member, "kick_members"):
            return await interaction.response.send_message("❌ I can't kick that member. Check my role position and permissions.", ephemeral=True)
        try:
            await member.send(self.config['kick_message'].format(reason=reason))
        except (discord.HTTPException, KeyError):
            pass

        await member.kick(reason=reason)
        await interaction.response.send_message(f"👢 Kicked {member.mention}")
        await self.log(interaction, "Kick", member, reason)

    @app_commands.default_permissions(ban_members=True)
    @app_commands.guild_only()
    @app_commands.command(name="ban", description="Ban a member from the server")
    @app_commands.describe(member="Member to ban", duration="Duration (e.g. 1d, 2h)", reason="Reason for ban")
    async def ban(self, interaction: discord.Interaction,
                  member: discord.Member,
                  duration: str = None,
                  reason: str = "No reason provided"):
        if not await self.can_moderate_member(interaction, member):
            return await interaction.response.send_message("You cannot moderate this member as they are higher ranked.")

        # Validate duration BEFORE executing the ban so we don't ban without a timer
        end_ts = None
        if duration:
            try:
                end_ts = datetime.datetime.utcnow().timestamp() + parse_time(duration)
            except ValueError:
                return await interaction.response.send_message(
                    "❌ Invalid duration format. Use like 1h, 30m, 2d", ephemeral=True
                )

        if not self._bot_can_remove(interaction.guild, member, "ban_members"):
            return await interaction.response.send_message("❌ I can't ban that member. Check my role position and permissions.", ephemeral=True)
        try:
            await member.send(
                self.config['ban_message'].format(duration=duration or "permanently", reason=reason)
            )
        except (discord.HTTPException, KeyError):
            pass

        await member.ban(reason=reason)
        self.db.clear_timed_actions(interaction.guild.id, member.id, "ban")
        await interaction.response.send_message(f"🔨 Banned {member.mention}")
        await self.log(interaction, "Ban", member, reason, duration)

        if end_ts:
            self.db.add_timed_action(
                guild_id=interaction.guild.id,
                action_type='ban',
                end_ts=end_ts,
                user_id=member.id,
            )

    @app_commands.default_permissions(ban_members=True)
    @app_commands.guild_only()
    @app_commands.command(name="unban", description="Unban a user from the server")
    @app_commands.describe(user_id="ID of user to unban", reason="Reason for unban")
    async def unban(self, interaction: discord.Interaction,
                    user_id: str,
                    reason: str = "No reason provided"):

        try:
            uid = int(user_id)
        except ValueError:
            return await interaction.response.send_message("❌ Invalid user ID format.", ephemeral=True)

        user = discord.Object(id=uid)
        try:
            await interaction.guild.unban(user, reason=reason)
            self.db.clear_timed_actions(interaction.guild.id, uid, "ban")
            await interaction.response.send_message(f"🔓 Unbanned user {uid}")
            await self.log(interaction, "Unban", user, reason)
        except discord.NotFound:
            await interaction.response.send_message("❌ User is not banned.", ephemeral=True)

    @app_commands.default_permissions(ban_members=True)
    @app_commands.guild_only()
    @app_commands.command(name="softban", description="Softban a member (kick with message deletion)")
    @app_commands.describe(member="Member to softban", reason="Reason for softban")
    async def softban(self, interaction: discord.Interaction,
                      member: discord.Member,
                      reason: str = "No reason provided"):
        if not await self.can_moderate_member(interaction, member):
            return await interaction.response.send_message("You cannot moderate this member as they are higher ranked.")

        await member.ban(reason=reason, delete_message_days=7)
        await interaction.guild.unban(member)
        self.db.clear_timed_actions(interaction.guild.id, member.id, "ban")
        await interaction.response.send_message(f"🛑 Softbanned {member.mention}")
        await self.log(interaction, "Softban", member, reason)

    @app_commands.default_permissions(manage_roles=True)
    @app_commands.guild_only()
    @app_commands.command(name="members", description="List members in specified roles")
    @app_commands.describe(roles="Roles to check (mention or ID)")
    async def members(self, interaction: discord.Interaction, roles: str):

        role_objects = []
        for part in roles.split():
            try:
                role_id = int(part.strip('<@&>'))
                role = interaction.guild.get_role(role_id)
                if role:
                    role_objects.append(role)
            except ValueError:
                continue

        if not role_objects:
            return await interaction.response.send_message(
                "❌ No valid roles provided.", ephemeral=True
            )

        unique_members = set()
        for role in role_objects[:5]:
            unique_members.update(role.members)

        member_count = len(unique_members)
        # 70 mentions keeps the message under Discord's 2000 character limit
        mentions     = [m.mention for m in list(unique_members)[:70]]
        role_names   = ", ".join(f"'{r.name}'" for r in role_objects[:5])
        if len(role_objects) > 5:
            role_names += f" (and {len(role_objects)-5} more)"

        parts = [
            f"**Found {member_count} members in specified roles:**",
            "",
            ", ".join(mentions) if mentions else "No members found.",
            f"\n*Roles checked: {role_names}*",
        ]
        await interaction.response.send_message("\n".join(parts), ephemeral=True)

    @app_commands.default_permissions(manage_guild=True)
    @app_commands.guild_only()
    @app_commands.command(name="announce", description="Send an announcement with markdown formatting.")
    async def announce(self, interaction: discord.Interaction,
                       content: str,
                       channel: discord.TextChannel = None):
        content = content.replace("\\n", "\n")
        channel = channel or interaction.channel
        await channel.send(content)
        await interaction.response.send_message(f"Announcement sent in {channel.mention}!", ephemeral=True)

    @app_commands.default_permissions(manage_roles=True)
    @app_commands.guild_only()
    @app_commands.command(name="temprole", description="Assign a temporary role")
    @app_commands.describe(member="Member", role="Role to assign", duration="Duration (e.g. 1h, 2d)")
    async def temprole(self, interaction: discord.Interaction,
                       member: discord.Member,
                       role: discord.Role,
                       duration: str):

        try:
            end = datetime.datetime.utcnow().timestamp() + parse_time(duration)
        except ValueError:
            return await interaction.response.send_message("❌ Invalid duration format.", ephemeral=True)

        if not await self.can_moderate_member(interaction, member):
            return await interaction.response.send_message("You cannot moderate this member as they are higher ranked.", ephemeral=True)
        if role >= interaction.user.top_role and interaction.user.id != interaction.guild.owner_id:
            return await interaction.response.send_message("❌ That role is not below your highest role.", ephemeral=True)
        try:
            await member.add_roles(role)
        except discord.HTTPException:
            return await interaction.response.send_message("❌ I can't give that role. Check my role position and permissions.", ephemeral=True)
        self.db.add_timed_action(
            guild_id=interaction.guild.id,
            action_type='temprole',
            end_ts=end,
            user_id=member.id,
            role_id=role.id,
        )
        await interaction.response.send_message(f"🎭 {role.name} → {member.mention} for {duration}")
        await self.log(interaction, "Temprole", member, role.name, duration)

    @app_commands.default_permissions(moderate_members=True)
    @app_commands.guild_only()
    @app_commands.command(name="mute", description="Mute a member")
    @app_commands.describe(member="Member to mute", duration="Duration (e.g. 1h, 2d)", reason="Reason")
    async def mute(self, interaction: discord.Interaction,
                   member: discord.Member,
                   duration: str = None,
                   reason: str = "No reason provided"):
        if not await self.can_moderate_member(interaction, member):
            return await interaction.response.send_message("You cannot moderate this member as they are higher ranked.")

        try:
            seconds = parse_time(duration) if duration else MAX_TIMEOUT
        except ValueError:
            seconds = 0
        if not 0 < seconds <= MAX_TIMEOUT:
            return await interaction.response.send_message("❌ Use a duration like 30m, 2h or 7d, up to 28d.", ephemeral=True)
        duration = duration or "28d"
        end_ts = datetime.datetime.utcnow().timestamp() + seconds

        try:
            await member.timeout(datetime.timedelta(seconds=seconds), reason=reason)
        except discord.Forbidden:
            return await interaction.response.send_message("❌ I can't time that member out. Check my role position and Timeout Members permission; administrators can't be timed out.", ephemeral=True)
        self.db.clear_timed_actions(interaction.guild.id, member.id, "mute")
        try:
            await member.send(
                self.config['mute_message'].format(duration=duration, reason=reason)
            )
        except (discord.Forbidden, KeyError):
            pass

        await interaction.response.send_message(f"🔇 Muted {member.mention}")
        await self.log(interaction, "Mute", member, reason, duration)

        if end_ts:
            self.db.add_timed_action(
                guild_id=interaction.guild.id,
                action_type='mute',
                end_ts=end_ts,
                user_id=member.id,
            )

    @app_commands.default_permissions(moderate_members=True)
    @app_commands.guild_only()
    @app_commands.command(name="unmute", description="Unmute a member")
    @app_commands.describe(member="Member to unmute", reason="Reason")
    async def unmute(self, interaction: discord.Interaction,
                     member: discord.Member,
                     reason: str = "No reason provided"):
        if not await self.can_moderate_member(interaction, member):
            return await interaction.response.send_message("You cannot moderate this member as they are higher ranked.")

        try:
            await member.timeout(None, reason=reason)
            await self._remove_legacy_mute(member)
        except discord.Forbidden:
            return await interaction.response.send_message("❌ I don't have permission to unmute that member.", ephemeral=True)
        self.db.clear_timed_actions(interaction.guild.id, member.id, "mute")

        try:
            await member.send(self.config['unmute_message'].format(reason=reason))
        except (discord.Forbidden, KeyError):
            pass

        await interaction.response.send_message(f"🔊 Unmuted {member.mention}")
        await self.log(interaction, "Unmute", member, reason)

    @app_commands.default_permissions(moderate_members=True)
    @app_commands.guild_only()
    @app_commands.command(name="warn", description="Warn a member")
    @app_commands.describe(member="Member to warn", reason="Reason")
    async def warn(self, interaction: discord.Interaction,
                   member: discord.Member,
                   reason: str = "No reason provided"):
        if not await self.can_moderate_member(interaction, member):
            return await interaction.response.send_message("You cannot moderate this member as they are higher ranked.")

        self.db.add_warning(
            guild_id=str(interaction.guild.id),
            user_id=str(member.id),
            reason=reason,
            moderator_id=interaction.user.id,
        )

        try:
            await member.send(self.config['warn_message'].format(reason=reason))
        except (discord.Forbidden, KeyError):
            pass

        await interaction.response.send_message(f"⚠️ Warned {member.mention}")
        await self.log(interaction, "Warn", member, reason)

    @warnings_grp.command(name="list", description="View warnings for a member")
    @app_commands.describe(member="Member to view warnings for")
    async def warnings(self, interaction: discord.Interaction, member: discord.Member):

        warns = self.db.get_warnings(str(interaction.guild.id), str(member.id))
        if not warns:
            return await interaction.response.send_message("✅ No warnings.")

        embed = discord.Embed(title=f"Warnings for {member}", color=discord.Color.orange())
        # Embeds allow 25 fields; show the newest while keeping their real numbers
        for i, w in list(enumerate(warns, 1))[-25:]:
            mod = interaction.guild.get_member(w["moderator_id"])
            embed.add_field(
                name=f"#{i}",
                value=f"{w['reason']} (by {mod or w['moderator_id']})",
                inline=False,
            )
        await interaction.response.send_message(embed=embed)

    @warnings_grp.command(name="delete", description="Delete a warning from a member")
    @app_commands.describe(member="Member", index="Warning number to delete")
    async def delwarn(self, interaction: discord.Interaction,
                      member: discord.Member,
                      index: int):
        if not await self.can_moderate_member(interaction, member):
            return await interaction.response.send_message("You cannot moderate this member as they are higher ranked.")

        ok = self.db.delete_warning(str(interaction.guild.id), str(member.id), index)
        if ok:
            await interaction.response.send_message(f"🗑️ Deleted warning #{index}")
        else:
            await interaction.response.send_message("❌ Warning not found.", ephemeral=True)

    @note_grp.command(name="add", description="Add a note about a member")
    @app_commands.describe(member="Member", text="Note content")
    async def note(self, interaction: discord.Interaction, member: discord.Member, text: str):

        self.db.add_note(
            guild_id=str(interaction.guild.id),
            user_id=str(member.id),
            note=text,
            moderator_id=interaction.user.id,
        )
        await interaction.response.send_message(f"📝 Note added for {member.mention}")

    @note_grp.command(name="list", description="View notes for a member")
    @app_commands.describe(member="Member")
    async def notes(self, interaction: discord.Interaction, member: discord.Member):

        ns = self.db.get_notes(str(interaction.guild.id), str(member.id))
        if not ns:
            return await interaction.response.send_message("✅ No notes.")

        embed = discord.Embed(title=f"Notes for {member}", color=discord.Color.blue())
        for i, n in list(enumerate(ns, 1))[-25:]:
            mod = interaction.guild.get_member(n["moderator_id"])
            embed.add_field(
                name=f"#{i}",
                value=f"{n['note']} (by {mod or n['moderator_id']})",
                inline=False,
            )
        await interaction.response.send_message(embed=embed)

    @note_grp.command(name="edit", description="Edit a note about a member")
    @app_commands.describe(member="Member", index="Note number", text="New content")
    async def editnote(self, interaction: discord.Interaction,
                       member: discord.Member,
                       index: int,
                       text: str):

        ok = self.db.edit_note(str(interaction.guild.id), str(member.id), index, text)
        if ok:
            await interaction.response.send_message(f"✏️ Edited note #{index}")
        else:
            await interaction.response.send_message("❌ Note not found.", ephemeral=True)

    @note_grp.command(name="delete", description="Delete a note about a member")
    @app_commands.describe(member="Member", index="Note number")
    async def delnote(self, interaction: discord.Interaction,
                      member: discord.Member,
                      index: int):

        ok = self.db.delete_note(str(interaction.guild.id), str(member.id), index)
        if ok:
            await interaction.response.send_message(f"🗑️ Deleted note #{index}")
        else:
            await interaction.response.send_message("❌ Note not found.", ephemeral=True)

    @note_grp.command(name="clear", description="Delete all notes for a member")
    @app_commands.describe(member="Member")
    async def clearnotes(self, interaction: discord.Interaction, member: discord.Member):

        self.db.clear_notes(str(interaction.guild.id), str(member.id))
        await interaction.response.send_message(f"🗑️ Cleared all notes for {member.mention}")

    @case_grp.command(name="history", description="View moderation logs for a member")
    @app_commands.describe(member="Member", page="Page number (default 1)")
    async def modlogs(self, interaction: discord.Interaction,
                      member: discord.Member,
                      page: int = 1):

        logs = self.db.get_modlogs_for_user(str(interaction.guild.id), member.id, page)
        embed = discord.Embed(title=f"Modlogs for {member}", color=discord.Color.blue())
        for l in logs:
            embed.add_field(
                name=f"Case #{l['case_id']} – {l['action']}",
                value=f"Reason: {l['reason'] or 'None'}\nTime: {l['timestamp']}",
                inline=False,
            )
        await interaction.response.send_message(embed=embed)

    @case_grp.command(name="view", description="View details of a specific case")
    @app_commands.describe(case_id="Case ID")
    async def case(self, interaction: discord.Interaction, case_id: int):

        l = self.db.get_case(str(interaction.guild.id), case_id)
        if not l:
            return await interaction.response.send_message("❌ Case not found.", ephemeral=True)

        u = interaction.guild.get_member(l['user_id']) or l['user_id']
        m = interaction.guild.get_member(l['moderator_id']) or l['moderator_id']

        embed = discord.Embed(title=f"Case #{case_id}", color=discord.Color.purple())
        embed.add_field(name="Action",    value=l['action'],           inline=True)
        embed.add_field(name="User",      value=str(u),                inline=True)
        embed.add_field(name="Moderator", value=str(m),                inline=True)
        embed.add_field(name="Reason",    value=l['reason'] or "None", inline=False)

        # Calculate expiry from the stored action timestamp, not from now
        if l['duration']:
            try:
                action_time = datetime.datetime.fromisoformat(l['timestamp'])
                secs = parse_time(l['duration'])
                expiry = action_time + datetime.timedelta(seconds=secs)
                ts = int(expiry.timestamp())
                embed.add_field(name="Until", value=f"<t:{ts}:R> (<t:{ts}:F>)", inline=True)
            except ValueError:
                pass

        await interaction.response.send_message(embed=embed)

    @app_commands.default_permissions(manage_guild=True)
    @app_commands.guild_only()
    @app_commands.command(name="ignored", description="List ignored users, roles, and channels")
    async def ignored(self, interaction: discord.Interaction):

        ig = self.config.get('ignored', {})
        embed = discord.Embed(title="Ignored Entities", color=discord.Color.dark_grey())
        embed.add_field(name="Users",    value="\n".join([f"<@{u}>"  for u in ig.get('users',    [])]) or "None", inline=True)
        embed.add_field(name="Roles",    value="\n".join([f"<@&{r}>" for r in ig.get('roles',    [])]) or "None", inline=True)
        embed.add_field(name="Channels", value="\n".join([f"<#{c}>"  for c in ig.get('channels', [])]) or "None", inline=True)
        await interaction.response.send_message(embed=embed)

    @case_grp.command(name="reason", description="Update reason for a mod log case")
    @app_commands.describe(case_id="Case ID", reason="New reason")
    async def reason(self, interaction: discord.Interaction, case_id: int, reason: str):

        ok = self.db.update_case_reason(str(interaction.guild.id), case_id, reason)
        if ok:
            await interaction.response.send_message(f"✅ Updated reason for case {case_id}.")
        else:
            await interaction.response.send_message("❌ Case not found.", ephemeral=True)

    @channel_grp.command(name="lock", description="Lock a text channel")
    async def lock(self, interaction: discord.Interaction,
                   channel: discord.TextChannel = None,
                   duration: str = None,
                   message: str = None):

        ch            = channel or interaction.channel
        everyone_perm = ch.permissions_for(interaction.guild.default_role)
        booster_role  = interaction.guild.get_role(self.config.get("booster_role_id"))
        booster_perm  = ch.permissions_for(booster_role) if booster_role else None

        if not (everyone_perm.send_messages or (booster_perm and booster_perm.send_messages)):
            return await interaction.response.send_message("❌ Channel is already locked or uneditable.", ephemeral=True)

        # Validate duration before locking
        end_ts = None
        if duration:
            try:
                end_ts = datetime.datetime.utcnow().timestamp() + parse_time(duration)
            except ValueError:
                return await interaction.response.send_message("❌ Invalid duration format.", ephemeral=True)

        await self._lock_text_channel(ch)

        if message:
            await ch.send(message)

        await interaction.response.send_message(f"🔒 Locked {ch.mention}")

        if end_ts:
            self.db.add_timed_action(
                guild_id=interaction.guild.id,
                action_type='unlock_ch',
                end_ts=end_ts,
                channel_id=ch.id,
            )

    @channel_grp.command(name="unlock", description="Unlock a previously locked channel")
    async def unlock(self, interaction: discord.Interaction,
                     channel: discord.TextChannel = None,
                     message: str = None):

        ch = channel or interaction.channel

        if not self.db.is_channel_locked(str(interaction.guild.id), ch.id):
            return await interaction.response.send_message("❌ Channel is not locked by the bot.", ephemeral=True)

        await self._unlock_text_channel(ch)

        if message:
            await ch.send(message)

        await interaction.response.send_message(f"🔓 Unlocked {ch.mention}")

    lockdown = app_commands.Group(name="lockdown", description="Server lockdown controls", guild_only=True, default_permissions=discord.Permissions(manage_channels=True))

    @lockdown.command(name="start", description="Lock all text channels (except excluded)")
    async def lockdown_start(self, interaction: discord.Interaction, message: str = None):

        excluded_ch  = set(self.config.get("lockdown_channels_exclude", []))
        excluded_cat = set(self.config.get("lockdown_categories_exclude", []))
        locked_count = 0
        failed = 0

        # Editing many channels takes longer than Discord's 3 second reply window
        await interaction.response.defer()

        for ch in interaction.guild.text_channels:
            if ch.id in excluded_ch or (ch.category_id and ch.category_id in excluded_cat):
                continue
            if ch.permissions_for(interaction.guild.default_role).send_messages:
                try:
                    await self._lock_text_channel(ch)
                    locked_count += 1
                    if message:
                        await ch.send(message)
                except discord.HTTPException:
                    failed += 1  # carry on so one bad channel doesn't stop the lockdown

        note = f" {failed} channels had errors; check my permissions." if failed else ""
        await interaction.followup.send(
            f"🔒 Server lockdown started. Locked {locked_count} channels.{note}"
        )

    @lockdown.command(name="end", description="End server lockdown and unlock affected channels")
    async def lockdown_end(self, interaction: discord.Interaction, message: str = None):

        locked_ids = self.db.get_locked_channels(str(interaction.guild.id))
        unlocked = 0
        failed = 0

        await interaction.response.defer()

        for ch_id in locked_ids:
            ch = interaction.guild.get_channel(ch_id)
            if not ch:
                self.db.unlock_channel(str(interaction.guild.id), ch_id)  # channel was deleted
                continue
            try:
                await self._unlock_text_channel(ch)
                unlocked += 1
                if message:
                    await ch.send(message)
            except discord.HTTPException:
                failed += 1  # stays recorded, so running the command again retries it

        note = f" {failed} failed; run this again once my permissions are fixed." if failed else ""
        await interaction.followup.send(f"🔓 Lockdown ended. Unlocked {unlocked} channels.{note}")

    @case_grp.command(name="active", description="View active moderations for a member")
    @app_commands.describe(member="Member to check", page="Page (default 1)")
    async def moderations(self, interaction: discord.Interaction,
                          member: discord.Member,
                          page: int = 1):

        all_actions = self.sql.fetchall(
            "SELECT * FROM timed_actions WHERE guild_id = ? AND user_id = ? ORDER BY end_ts",
            (interaction.guild.id, member.id),
        )
        pag = all_actions[(page - 1) * 5: page * 5]

        embed = discord.Embed(title=f"Active moderations for {member}", color=discord.Color.green())
        for t in pag:
            embed.add_field(
                name=t['type'].title(),
                value=f"Ends <t:{int(t['end_ts'])}:R>",
                inline=False,
            )
        if not embed.fields:
            embed.description = "No active moderations"

        await interaction.response.send_message(embed=embed)

    @case_grp.command(name="stats", description="View moderation statistics for a moderator")
    @app_commands.describe(member="Moderator to view stats for")
    async def modstats(self, interaction: discord.Interaction, member: discord.Member):

        rows = self.db.get_modstats(str(interaction.guild.id), member.id)
        if not rows:
            return await interaction.response.send_message(
                f"📊 No moderation actions found for {member.mention}"
            )

        total = sum(r["cnt"] for r in rows)
        embed = discord.Embed(title=f"Moderation Stats for {member}", color=discord.Color.blurple())
        for r in rows:
            embed.add_field(name=r["action"], value=str(r["cnt"]), inline=True)
        embed.set_footer(text=f"Total actions: {total}")
        await interaction.response.send_message(embed=embed)

    @case_grp.command(name="duration", description="Change duration of a timed moderation")
    @app_commands.describe(case_id="Case ID", limit="New duration (e.g. 1h, 2d)")
    async def duration(self, interaction: discord.Interaction, case_id: int, limit: str):

        # Validate first so a typo is never written into the case
        try:
            parse_time(limit)
        except ValueError:
            return await interaction.response.send_message("❌ Invalid duration format.", ephemeral=True)

        case = self.db.get_case(str(interaction.guild.id), case_id)
        if case and case["action"].lower() == "mute":
            try:
                seconds = parse_time(limit)
            except ValueError:
                seconds = 0
            member = interaction.guild.get_member(int(case["user_id"]))
            if not 0 < seconds <= MAX_TIMEOUT or member is None:
                return await interaction.response.send_message("❌ The member must still be here, and the duration 28d or less.", ephemeral=True)
            try:
                await member.timeout(datetime.timedelta(seconds=seconds))
            except discord.Forbidden:
                return await interaction.response.send_message("❌ I can't change that member's timeout.", ephemeral=True)

        ok = self.db.update_case_duration(str(interaction.guild.id), case_id, limit)
        if not ok:
            return await interaction.response.send_message("❌ Case not found or not timed.", ephemeral=True)

        l = self.db.get_case(str(interaction.guild.id), case_id)
        try:
            new_end = datetime.datetime.utcnow().timestamp() + parse_time(limit)
            self.db.update_timed_action_end(
                guild_id=interaction.guild.id,
                action_type=l['action'].lower(),
                user_id=l['user_id'],
                new_end=new_end,
            )
            await interaction.response.send_message(f"✅ Updated duration for case {case_id} to {limit}")
        except ValueError:
            await interaction.response.send_message("❌ Invalid duration format.", ephemeral=True)

    @app_commands.command(name="fireboard", description="View fireboard stats for a message")
    @app_commands.describe(link="Message link to check")
    async def fireboard(self, interaction: discord.Interaction, link: str):

        try:
            parts      = link.split('/')
            message_id = int(parts[-1])
            channel_id = int(parts[-2])

            channel = interaction.guild.get_channel(channel_id)
            if not channel:
                return await interaction.response.send_message("❌ Channel not found.", ephemeral=True)

            message = await channel.fetch_message(message_id)
            embed   = discord.Embed(
                title="Fireboard Stats",
                description=f"Stats for [this message]({link})",
                color=discord.Color.orange(),
            )
            embed.add_field(name="🔥 Reactions", value=str(len(message.reactions)))
            embed.add_field(name="💬 Replies",   value="Not tracked")
            await interaction.response.send_message(embed=embed)

        except (IndexError, ValueError, discord.NotFound, discord.Forbidden):
            await interaction.response.send_message(
                "❌ Invalid message link or unable to fetch message.", ephemeral=True
            )


async def setup(bot):
    await bot.add_cog(Moderation(bot))