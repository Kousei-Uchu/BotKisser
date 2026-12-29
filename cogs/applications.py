import os, json, logging
import discord
from discord import app_commands
from discord.ext import commands, tasks
import aiohttp
from utils.arcade.store import cmd as store_cmd
from utils.config_manager import ConfigManager

logger = logging.getLogger("applications")
GUILD_ID = int(os.environ.get("DISCORD_GUILD_ID") or os.environ.get("DISCORD_GUILD") or os.environ.get("ARCADE_SERVER_ID") or "0")
APP_ID = os.environ.get("DISCORD_CLIENT_ID") or os.environ.get("DISCORD_APP_ID")

def _load_ids():
    cfg = ConfigManager('config.json').load_config() or {}
    app_cfg = cfg.get('applications') or cfg.get('introdms') or cfg.get('intro_dms') or {}
    # fall back to intro DMs hardcoded IDs
    review = app_cfg.get('review_channel_id') or app_cfg.get('target_channel_id') or 1071601578181664910
    member = app_cfg.get('member_role_id') or 1388159784221413472
    return int(review), int(member)

def _get(key):
    raw = store_cmd("GET", key)
    return json.loads(raw) if raw else None
def _set(key, value):
    store_cmd("SET", key, json.dumps(value))

async def _push_metadata(session: dict, *, is_member: bool, submitted: bool):
    token = session.get("accessToken")
    if not token or not APP_ID:
        return False
    body = {
        "platform_name": "The Den",
        "platform_username": session.get("username") or "member",
        "metadata": {"verified": 1, "is_member": 1 if is_member else 0, "application_submitted": 1 if submitted else 0},
    }
    async with aiohttp.ClientSession() as s:
        async with s.put(
            f"https://discord.com/api/v10/users/@me/applications/{APP_ID}/role-connection",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json=body,
        ) as r:
            return r.status < 300

class ReviewView(discord.ui.View):
    def __init__(self, cog):
        super().__init__(timeout=None)
        self.cog = cog

    @discord.ui.button(label="Accept", style=discord.ButtonStyle.green, custom_id="denapp:accept")
    async def accept(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.cog.handle_decision(interaction, accepted=True)

    @discord.ui.button(label="Deny", style=discord.ButtonStyle.red, custom_id="denapp:deny")
    async def deny(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.cog.handle_decision(interaction, accepted=False)

    @discord.ui.button(label="Interview", style=discord.ButtonStyle.blurple, custom_id="denapp:interview")
    async def interview(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.cog.handle_interview(interaction)

class ApplicationsCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.review_channel_id, self.member_role_id = _load_ids()
        self.bot.add_view(ReviewView(self))
        self.poll.start()

    def cog_unload(self):
        self.poll.cancel()

    def _pending_key(self, uid): return f"lr:review:{uid}"

    def _calc_age(self, value):
        from datetime import datetime
        try:
            val = int(str(value).strip())
            year = datetime.now().year
            if 1900 <= val <= year: return year - val
            if 8 <= val <= 100: return val
        except Exception:
            pass
        return None

    def _age_bracket(self, age):
        if age < 16: return "13-15"
        if age < 18: return "16-17"
        if age < 21: return "18-20"
        if age < 31: return "21-30"
        if age < 41: return "31-40"
        return "40+"

    def _build_intro_embed(self, answers: dict) -> discord.Embed:
        # Public-facing intro embed (staff-review style layout, public fields only)
        embed = discord.Embed(title="Get to know me!", color=discord.Color.blue())
        public_fields = [
            ("Preferred Name", "preferredName", True),
            ("Pronouns", "pronouns", True),
            ("Reddit", "redditUsername", True),
            ("Pronouns Page", "pronounsPage", True),
            ("About", "about", False),
            ("Fursona Name", "fursonaName", True),
            ("Fursona Species", "fursonaSpecies", True),
            ("About Fursona", "aboutFursona", False),
            ("Favourite Quote", "favouriteQuote", False),
            ("My Timezone", "timezone", True),
        ]
        skip = {"discoverySource", "age", "birthday", "joinGoals"}
        for name, key, inline in public_fields:
            val = str(answers.get(key) or "").strip()
            if val and val.lower() not in {"", "n/a", "skipped"}:
                embed.add_field(name=name, value=val[:1024], inline=inline)
        # include any extra non-empty public custom fields
        known = {k for _, k, _ in public_fields} | skip
        for k, v in answers.items():
            if k in known:
                continue
            val = str(v or "").strip()
            if val and val.lower() not in {"", "n/a", "skipped"}:
                embed.add_field(name=k, value=val[:1024], inline=False)
        return embed

    async def _post_intro_from_application(self, interaction: discord.Interaction, uid: str, app: dict):
        answers = app.get("answers") or {}
        cfg = (ConfigManager('config.json').load_config() or {})
        intro_cfg = cfg.get("intro") or {}
        channel_id = intro_cfg.get("channel_id")
        guild = interaction.guild
        if not guild or not channel_id:
            return None
        channel = guild.get_channel(int(channel_id))
        if channel is None:
            try:
                channel = await guild.fetch_channel(int(channel_id))
            except Exception:
                channel = None
        member = guild.get_member(int(uid))
        if member is None:
            try:
                member = await guild.fetch_member(int(uid))
            except Exception:
                member = None
        if not channel or not member:
            return None

        # Age role (same as intro system)
        age = self._calc_age(answers.get("age"))
        if age is not None:
            role_id = (intro_cfg.get("age_roles") or {}).get(self._age_bracket(age))
            if role_id:
                role = guild.get_role(int(role_id))
                if role:
                    try:
                        await member.add_roles(role, reason="Age role from application")
                    except Exception:
                        pass

        embed = self._build_intro_embed(answers)
        msg = await channel.send(content=f"Here is {member.mention}'s intro!", embed=embed)
        return msg.id

    async def handle_interview(self, interaction: discord.Interaction):
        if not interaction.guild or not interaction.user.guild_permissions.manage_roles:
            await interaction.response.send_message("No permission.", ephemeral=True)
            return
        uid = None
        if interaction.message and interaction.message.embeds:
            for f in interaction.message.embeds[0].fields:
                if f.name == "User ID":
                    uid = f.value.strip()
        if not uid:
            await interaction.response.send_message("Could not find user ID.", ephemeral=True)
            return
        cfg = (ConfigManager('config.json').load_config() or {})
        app_cfg = cfg.get('applications') or cfg.get('introdms') or {}
        target_server_id = int(app_cfg.get('target_server_id') or interaction.guild.id)
        interview_category_id = int(app_cfg.get('interview_category_id') or cfg.get('introdms', {}).get('interview_category_id') or 1369630301235445820)
        guild = self.bot.get_guild(target_server_id) or interaction.guild
        category = discord.utils.get(guild.categories, id=interview_category_id)
        member = guild.get_member(int(uid))
        if member is None:
            try:
                member = await guild.fetch_member(int(uid))
            except Exception:
                member = None
        channel_name = f"interview-{(member.name if member else uid).lower()}"
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            interaction.user: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True),
        }
        if member:
            overwrites[member] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)
        bot_member = guild.me
        if bot_member:
            overwrites[bot_member] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, manage_channels=True)
        interview_channel = await guild.create_text_channel(channel_name, category=category, overwrites=overwrites, reason=f"Interview for {uid}")
        app = _get(f"lr:app:{uid}") or {}
        app["status"] = "interview"
        app["interviewBy"] = str(interaction.user.id)
        app["interviewAt"] = discord.utils.utcnow().isoformat()
        app["interviewChannelId"] = str(interview_channel.id)
        _set(f"lr:app:{uid}", app)
        _set(self._pending_key(uid), "interview")
        embed = interaction.message.embeds[0] if interaction.message.embeds else discord.Embed(title="Application")
        action = discord.Embed(title="Action Log", color=discord.Color.blurple())
        action.add_field(name="Interview Opened", value=f"{interaction.user.mention} started an interview for <@{uid}>. {interview_channel.mention}", inline=False)
        await interaction.message.edit(embeds=[embed, action], view=None)
        await interaction.response.send_message(f"Interview channel created: {interview_channel.mention}", ephemeral=True)

    async def handle_decision(self, interaction: discord.Interaction, *, accepted: bool):
        if not interaction.guild or not interaction.user.guild_permissions.manage_roles:
            await interaction.response.send_message("No permission.", ephemeral=True)
            return
        uid = None
        # extract from embed
        if interaction.message and interaction.message.embeds:
            for f in interaction.message.embeds[0].fields:
                if f.name == "User ID":
                    uid = f.value.strip()
        if not uid:
            await interaction.response.send_message("Could not find user ID.", ephemeral=True)
            return
        app = _get(f"lr:app:{uid}") or {}
        session = _get(f"lr:session:{uid}") or {}
        app["status"] = "accepted" if accepted else "denied"
        app["decidedBy"] = str(interaction.user.id)
        app["decidedAt"] = discord.utils.utcnow().isoformat()
        _set(f"lr:app:{uid}", app)
        _set(self._pending_key(uid), "done")
        pushed = await _push_metadata(session, is_member=accepted, submitted=True)

        if accepted and interaction.guild:
            member = interaction.guild.get_member(int(uid))
            if member is None:
                try:
                    member = await interaction.guild.fetch_member(int(uid))
                except Exception:
                    member = None
            # Grant member role like the old DM interview accept flow (default on)
            try:
                cfg = (ConfigManager('config.json').load_config() or {}).get('applications') or {}
            except Exception:
                cfg = {}
            grant_role = cfg.get('grant_role_on_accept', True)
            role_given = False
            if grant_role:
                role = interaction.guild.get_role(self.member_role_id) if self.member_role_id else None
                if member and role:
                    try:
                        await member.add_roles(role, reason=f"Den application accepted by {interaction.user}")
                        role_given = True
                    except Exception as e:
                        logger.warning("Failed to grant denmate role: %s", e)
            # Post intro to intro channel (ported intro process)
            try:
                intro_msg_id = await self._post_intro_from_application(interaction, uid, app)
                if intro_msg_id:
                    app["introMessageId"] = str(intro_msg_id)
                    app["introChannelId"] = str((ConfigManager('config.json').load_config() or {}).get('intro', {}).get('channel_id') or '')
                    _set(f"lr:app:{uid}", app)
            except Exception as e:
                logger.warning("Failed to post intro from application: %s", e)
            # DM the user (like old flow)
            if member:
                try:
                    await member.send("Your application has been accepted! Welcome to The Den!")
                except Exception:
                    pass
        elif not accepted and interaction.guild:
            member = interaction.guild.get_member(int(uid))
            if member:
                try:
                    await member.send("Your application was not accepted this time. You can apply again later.")
                except Exception:
                    pass

        status = "Accepted" if accepted else "Denied"
        color = discord.Color.green() if accepted else discord.Color.red()
        embed = interaction.message.embeds[0] if interaction.message.embeds else discord.Embed(title="Application")
        action = discord.Embed(title="Action Log", color=color)
        action.add_field(name=status, value=f"{interaction.user.mention} {status.lower()} <@{uid}>. Metadata pushed: {'yes' if pushed else 'no'}", inline=False)
        await interaction.message.edit(embeds=[embed, action], view=None)
        await interaction.response.send_message(f"{status} <@{uid}>.", ephemeral=True)

    async def _update_intro_message(self, app: dict, uid: str):
        cfg = (ConfigManager('config.json').load_config() or {})
        intro_cfg = cfg.get("intro") or {}
        guild_id = int(cfg.get("applications", {}).get("target_server_id") or cfg.get("introdms", {}).get("target_server_id") or self.bot.guilds[0].id if self.bot.guilds else 0)
        guild = self.bot.get_guild(guild_id) if guild_id else (self.bot.guilds[0] if self.bot.guilds else None)
        if guild is None:
            return False
        channel_id = app.get("introChannelId") or intro_cfg.get("channel_id")
        msg_id = app.get("introMessageId")
        answers = app.get("answers") or {}
        member = guild.get_member(int(uid))
        if member is None:
            try:
                member = await guild.fetch_member(int(uid))
            except Exception:
                member = None
        # update age role too
        if member:
            age = self._calc_age(answers.get("age"))
            if age is not None:
                role_id = (intro_cfg.get("age_roles") or {}).get(self._age_bracket(age))
                if role_id:
                    role = guild.get_role(int(role_id))
                    if role:
                        try:
                            await member.add_roles(role, reason="Age role from application edit")
                        except Exception:
                            pass
        if not channel_id or not msg_id:
            # No existing intro message to edit; if accepted and missing, post a new one.
            if member and channel_id:
                channel = guild.get_channel(int(channel_id)) or await guild.fetch_channel(int(channel_id))
                embed = self._build_intro_embed(answers)
                msg = await channel.send(content=f"Here is {member.mention}'s intro!", embed=embed)
                app["introMessageId"] = str(msg.id)
                app["introChannelId"] = str(channel_id)
                app["introNeedsUpdate"] = False
                _set(f"lr:app:{uid}", app)
                return True
            return False
        channel = guild.get_channel(int(channel_id))
        if channel is None:
            try:
                channel = await guild.fetch_channel(int(channel_id))
            except Exception:
                return False
        try:
            msg = await channel.fetch_message(int(msg_id))
        except Exception:
            # message missing; create new one
            if member:
                embed = self._build_intro_embed(answers)
                msg = await channel.send(content=f"Here is {member.mention}'s intro!", embed=embed)
                app["introMessageId"] = str(msg.id)
                app["introChannelId"] = str(channel_id)
                app["introNeedsUpdate"] = False
                _set(f"lr:app:{uid}", app)
                return True
            return False
        embed = self._build_intro_embed(answers)
        content = f"Here is {member.mention}'s intro!" if member else (msg.content or "Intro")
        await msg.edit(content=content, embed=embed)
        app["introNeedsUpdate"] = False
        _set(f"lr:app:{uid}", app)
        return True

    @tasks.loop(seconds=30)
    async def poll(self):
        try:
            ids = await asyncio.to_thread(store_cmd, "LRANGE", "lr:apps", 0, 50) or []
        except Exception:
            return
        for uid in ids:
            try:
                if not uid or not str(uid).isdigit(): continue
                app = await asyncio.to_thread(_get, f"lr:app:{uid}")
                if not app: continue

                # Accepted intro edits: update intro message, no staff notification.
                if app.get("status") == "accepted" and app.get("introNeedsUpdate"):
                    try:
                        await self._update_intro_message(app, str(uid))
                    except Exception as e:
                        logger.warning("intro update failed for %s: %s", uid, e)
                    continue

                if app.get("status") != "submitted": continue
                if not self.review_channel_id:
                    continue
                channel = self.bot.get_channel(self.review_channel_id)
                if not isinstance(channel, discord.TextChannel):
                    continue
                marker = await asyncio.to_thread(_get, self._pending_key(str(uid)))
                if marker: continue
                answers = app.get("answers") or {}
                embed = discord.Embed(title="New Den Application", color=discord.Color.blurple())
                embed.add_field(name="User", value=f"<@{uid}> ({app.get('username','')})", inline=False)
                embed.add_field(name="User ID", value=str(uid), inline=True)
                embed.add_field(name="Preferred Name", value=(answers.get("preferredName") or "-")[:1024], inline=True)
                embed.add_field(name="Pronouns", value=(answers.get("pronouns") or "-")[:1024], inline=True)
                embed.add_field(name="Age", value=(answers.get("age") or "-")[:256], inline=True)
                embed.add_field(name="Birthday", value=(answers.get("birthday") or "-")[:256], inline=True)
                embed.add_field(name="Reddit", value=(answers.get("redditUsername") or "-")[:256], inline=True)
                embed.add_field(name="Pronouns Page", value=(answers.get("pronounsPage") or "-")[:256], inline=True)
                embed.add_field(name="About", value=(answers.get("about") or "-")[:1024], inline=False)
                embed.add_field(name="Fursona Name", value=(answers.get("fursonaName") or "-")[:256], inline=True)
                embed.add_field(name="Fursona Species", value=(answers.get("fursonaSpecies") or "-")[:256], inline=True)
                embed.add_field(name="About Fursona", value=(answers.get("aboutFursona") or "-")[:1024], inline=False)
                embed.add_field(name="Join Goals", value=(answers.get("joinGoals") or answers.get("goals") or "-")[:1024], inline=False)
                src = answers.get("discoverySource") or answers.get("source")
                if src:
                    embed.add_field(name="Discovery Source", value=str(src)[:256], inline=False)
                if answers.get("timezone"):
                    embed.add_field(name="My Timezone", value=str(answers.get("timezone"))[:256], inline=False)
                embed.set_footer(text="Accept/deny records review status, updates metadata, grants Denmate role on accept, and posts the intro.")
                await channel.send(embed=embed, view=ReviewView(self))
                _set(self._pending_key(str(uid)), "posted")
                tz = answers.get("timezone")
                if tz:
                    try:
                        from utils.db_handlers.timezones_db import TimezonesDB
                        TimezonesDB().set_timezone(int(uid), tz, source="application", overwrite=False)
                    except Exception:
                        pass
            except Exception as e:
                logger.warning("application poll failed for %s: %s", uid, e)

    @poll.before_loop
    async def before_poll(self):
        await self.bot.wait_until_ready()

async def setup(bot):
    await bot.add_cog(ApplicationsCog(bot))
