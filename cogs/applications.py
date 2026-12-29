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

    async def _post_intro_from_application(self, interaction: discord.Interaction, uid: str, app: dict):
        answers = app.get("answers") or {}
        cfg = (ConfigManager('config.json').load_config() or {})
        intro_cfg = cfg.get("intro") or {}
        channel_id = intro_cfg.get("channel_id")
        guild = interaction.guild
        if not guild or not channel_id:
            return
        channel = guild.get_channel(int(channel_id))
        member = guild.get_member(int(uid))
        if not channel or not member:
            return

        # Same style as IntroSystem: "Get to know me!" embed with fields
        embed = discord.Embed(title="Get to know me!", color=discord.Color.blue())
        # map form ids to display names like intro sheet headers
        label_map = [
            ("Preferred Name", "preferredName"),
            ("Pronouns", "pronouns"),
            ("Reddit Username", "redditUsername"),
            ("Pronouns Page", "pronounsPage"),
            ("About", "about"),
            ("Fursona Name", "fursonaName"),
            ("Fursona Species", "fursonaSpecies"),
            ("About Fursona", "aboutFursona"),
            ("Favourite Quote", "favouriteQuote"),
        ]
        skip = {"discoverySource", "age", "birthday", "joinGoals"}
        for name, key in label_map:
            val = str(answers.get(key) or "").strip()
            if val and val.lower() not in {"", "n/a", "skipped"}:
                embed.add_field(name=name, value=val[:1024], inline=False)
        # include any extra non-empty fields (except skipped ones)
        for k, v in answers.items():
            if k in skip or any(k == kk for _, kk in label_map): continue
            val = str(v or "").strip()
            if val and val.lower() not in {"", "n/a", "skipped"}:
                embed.add_field(name=k, value=val[:1024], inline=False)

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

        await channel.send(content=f"Here is {member.mention}'s intro!", embed=embed)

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
            # Grant member role like the old DM interview accept flow (default on)
            try:
                cfg = (ConfigManager('config.json').load_config() or {}).get('applications') or {}
            except Exception:
                cfg = {}
            grant_role = cfg.get('grant_role_on_accept', True)
            if grant_role:
                role = interaction.guild.get_role(self.member_role_id) if self.member_role_id else None
                if member and role:
                    try:
                        await member.add_roles(role, reason=f"Den application accepted by {interaction.user}")
                    except Exception:
                        pass
            # Post intro to intro channel (ported intro process)
            try:
                await self._post_intro_from_application(interaction, uid, app)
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

    @tasks.loop(seconds=30)
    async def poll(self):
        try:
            ids = store_cmd("LRANGE", "lr:apps", 0, 50) or []
        except Exception:
            return
        if not self.review_channel_id:
            return
        channel = self.bot.get_channel(self.review_channel_id)
        if not isinstance(channel, discord.TextChannel):
            return
        for uid in ids:
            try:
                if not uid or not str(uid).isdigit(): continue
                app = _get(f"lr:app:{uid}")
                if not app or app.get("status") != "submitted": continue
                marker = _get(self._pending_key(str(uid)))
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
                    embed.add_field(name="Timezone", value=str(answers.get("timezone"))[:256], inline=False)
                embed.set_footer(text="Accept/deny records review status and updates Botkisser metadata. Denmate role is not auto-granted.")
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
