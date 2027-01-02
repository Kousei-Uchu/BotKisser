import os, re, json, logging, asyncio
import discord
from discord import app_commands
from discord.ext import commands, tasks
import aiohttp
from utils import interview
from utils.arcade.store import cmd as store_cmd
from utils.config_manager import ConfigManager

logger = logging.getLogger("applications")
GUILD_ID = int(os.environ.get("DISCORD_GUILD_ID") or os.environ.get("DISCORD_GUILD") or os.environ.get("ARCADE_SERVER_ID") or "0")
APP_ID = os.environ.get("DISCORD_CLIENT_ID") or os.environ.get("DISCORD_APP_ID")

def _load_ids():
    cfg = ConfigManager('config.json').load_config() or {}
    app_cfg = cfg.get('applications') or cfg.get('introdms') or cfg.get('intro_dms') or {}
    # fall back to intro DMs hardcoded IDs
    review = os.environ.get('DEN_APPLY_REVIEW_CHANNEL_ID') or app_cfg.get('review_channel_id') or app_cfg.get('target_channel_id') or 1071601578181664910
    member = os.environ.get('DEN_MEMBER_ROLE_ID') or app_cfg.get('member_role_id') or 1388159784221413472
    return int(review), int(member)

def _get(key):
    raw = store_cmd("GET", key)
    return json.loads(raw) if raw else None
def _set(key, value):
    store_cmd("SET", key, json.dumps(value))
async def _aget(key):
    return await asyncio.to_thread(_get, key)
async def _aset(key, value):
    await asyncio.to_thread(_set, key, value)

def _get_many(keys):
    """One store command however many keys there are."""
    if not keys:
        return []
    out = []
    for raw in store_cmd("MGET", *keys):
        try:
            out.append(json.loads(raw) if raw else None)
        except ValueError:
            out.append(None)
    return out

# Forms other than the Den application. The site writes these to lr:form:<id>:<user>.
OTHER_FORMS = {"ban-appeal": "Ban Appeal", "moderator-application": "Moderator Application"}
LABELS = {
    "preferredName": "Preferred Name", "pronouns": "Pronouns", "redditUsername": "Reddit",
    "pronounsPage": "Pronouns Page", "about": "About", "age": "Age", "birthday": "Birthday",
    "favouriteQuote": "Favourite Quote", "fursonaName": "Fursona Name", "fursonaSpecies": "Fursona Species",
    "aboutFursona": "About Fursona", "joinGoals": "Join Goals", "discoverySource": "Discovery Source",
    "timezone": "My Timezone",
}

def _label(key, questions=None):
    return str(LABELS.get(key) or (questions or {}).get(key, {}).get("label") or key)[:256]

def _filled(value):
    value = str(value or "").strip()
    return "" if value.lower() in {"", "n/a", "skipped"} else value

def _fit(embed: discord.Embed, pairs):
    """Add fields while staying inside Discord's limits (25 fields, 6000 characters)."""
    for name, value, inline in pairs:
        room = 5700 - len(embed)
        if len(embed.fields) >= 24 or room <= len(name) + 20:
            embed.add_field(name="More", value="Some answers didn't fit. See the dashboard or ask the member.", inline=False)
            break
        limit = min(1024, room - len(name))
        embed.add_field(name=name, value=value if len(value) <= limit else value[:limit - 1] + "…", inline=inline)
    return embed

def _form_questions(form_id="den-application") -> dict:
    """Question definitions saved from the dashboard, by id."""
    try:
        forms = (_get("site:forms") or {}).get("forms") or []
    except Exception:
        return {}
    form = next((f for f in forms if f.get("id") == form_id), {})
    return {q.get("id"): q for q in form.get("questions") or []}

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
    def __init__(self, cog, *, interview: bool = True):
        super().__init__(timeout=None)
        self.cog = cog
        if not interview:  # already being interviewed: staff still need Accept and Deny
            self.remove_item(self.interview)

    @discord.ui.button(label="Accept", style=discord.ButtonStyle.green, custom_id="denapp:accept")
    async def accept(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.cog.handle_decision(interaction, accepted=True)

    @discord.ui.button(label="Deny", style=discord.ButtonStyle.red, custom_id="denapp:deny")
    async def deny(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.cog.handle_decision(interaction, accepted=False)

    @discord.ui.button(label="Interview", style=discord.ButtonStyle.blurple, custom_id="denapp:interview")
    async def interview(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.cog.handle_interview(interaction)

class FormDecision(discord.ui.DynamicItem[discord.ui.Button],
                   template=r"formreview:(?P<verdict>accept|deny):(?P<uid>\d+):(?P<form>[\w-]{1,60})"):
    """Accept or Deny on a ban appeal, moderator application or custom form. Works after restarts."""

    def __init__(self, verdict: str, uid: str, form_id: str):
        accept = verdict == "accept"
        super().__init__(discord.ui.Button(
            label="Accept" if accept else "Deny",
            style=discord.ButtonStyle.green if accept else discord.ButtonStyle.red,
            custom_id=f"formreview:{verdict}:{uid}:{form_id}"))
        self.verdict, self.uid, self.form_id = verdict, uid, form_id

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls(match["verdict"], match["uid"], match["form"])

    async def callback(self, interaction: discord.Interaction):
        cog = interaction.client.get_cog("ApplicationsCog")
        await cog.decide_form(interaction, self.form_id, self.uid, accepted=self.verdict == "accept")

def _form_view(form_id: str, uid: str):
    if not re.fullmatch(r"[\w-]{1,60}", form_id):
        return None
    view = discord.ui.View(timeout=None)
    for verdict in ("accept", "deny"):
        view.add_item(FormDecision(verdict, uid, form_id))
    return view

class ApplicationsCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.review_channel_id, self.member_role_id = _load_ids()
        self._decisions = asyncio.Lock()
        self.bot.add_view(ReviewView(self))
        self.bot.add_dynamic_items(FormDecision)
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

    def _build_intro_embed(self, answers: dict, questions: dict | None = None) -> discord.Embed:
        """The public intro. Only fields meant to be public: a custom question has to be marked public."""
        public = ["preferredName", "pronouns", "redditUsername", "pronounsPage", "about", "fursonaName",
                  "fursonaSpecies", "aboutFursona", "favouriteQuote", "timezone"]
        private = {"discoverySource", "age", "birthday", "joinGoals"}
        questions = questions or {}
        public += [k for k, q in questions.items() if q.get("published") is True and k not in public and k not in private]
        long = {"about", "aboutFursona", "favouriteQuote"}
        keys = [k for k in public if questions.get(k, {}).get("published") is not False]
        pairs = [(_label(k, questions), v, k in LABELS and k not in long) for k in keys if (v := _filled(answers.get(k)))]
        return _fit(discord.Embed(title="Get to know me!", color=discord.Color.blue()), pairs)

    def _review_embed(self, uid: str, app: dict, questions: dict) -> discord.Embed:
        answers = app.get("answers") or {}
        edited = app.get("editedAt")
        embed = discord.Embed(title="Den Application" + (" (edited)" if edited else ""), color=discord.Color.blurple())
        embed.add_field(name="User", value=f"<@{uid}> ({str(app.get('username', ''))[:80]})", inline=False)
        embed.add_field(name="User ID", value=str(uid), inline=True)
        age = self._calc_age(answers.get("age"))
        if age is not None and age < 13:
            embed.add_field(name="⚠️ Age check", value="Under 13. Discord doesn't allow this.", inline=False)
        order = ["preferredName", "pronouns", "age", "birthday", "redditUsername", "pronounsPage", "about",
                 "fursonaName", "fursonaSpecies", "aboutFursona", "favouriteQuote", "joinGoals",
                 "discoverySource", "timezone"]
        order += [k for k in answers if k not in order and not k.startswith("__")]
        long = {"about", "aboutFursona", "joinGoals"}
        pairs = [(_label(k, questions), v, k in LABELS and k not in long) for k in order if (v := _filled(answers.get(k)))]
        _fit(embed, pairs)
        embed.set_footer(text="Accepting grants the member role and posts the intro.")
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

        embed = self._build_intro_embed(answers, await asyncio.to_thread(_form_questions))
        msg = await channel.send(content=f"Here is {member.mention}'s intro!", embed=embed)
        return msg.id

    async def _application_for(self, interaction: discord.Interaction):
        """Checks shared by the three review buttons. Acknowledges the click, then loads the application."""
        if not interaction.guild or not interaction.user.guild_permissions.manage_roles:
            await interaction.response.send_message("You need Manage Roles to review applications.", ephemeral=True)
            return None
        embed = interaction.message.embeds[0] if interaction.message and interaction.message.embeds else None
        uid = next((f.value.strip() for f in embed.fields if f.name == "User ID"), None) if embed else None
        if not uid or not uid.isdigit():
            await interaction.response.send_message("I couldn't find the applicant's ID on this message.", ephemeral=True)
            return None
        # the store is slow enough to miss Discord's 3 second limit, so answer first
        await interaction.response.defer(ephemeral=True)
        return uid, embed, await _aget(f"lr:app:{uid}") or {}

    async def _member(self, guild: discord.Guild, uid: str):
        member = guild.get_member(int(uid))
        if member is None:
            try:
                member = await guild.fetch_member(int(uid))
            except discord.HTTPException:
                member = None
        return member

    async def handle_interview(self, interaction: discord.Interaction):
        async with self._decisions:
            found = await self._application_for(interaction)
            if not found:
                return
            uid, embed, app = found
            if app.get("status") in {"interview", "accepted", "denied"}:
                return await interaction.followup.send(f"This application is already {app['status']}.", ephemeral=True)
            cfg = (ConfigManager('config.json').load_config() or {})
            app_cfg = cfg.get('applications') or cfg.get('introdms') or {}
            guild = self.bot.get_guild(int(app_cfg.get('target_server_id') or interaction.guild.id)) or interaction.guild
            category_id = int(app_cfg.get('interview_category_id') or (cfg.get('introdms') or {}).get('interview_category_id') or 1369630301235445820)
            category = discord.utils.get(guild.categories, id=category_id)
            member = await self._member(guild, uid)
            # start from the category's permissions so other staff can still see the channel
            overwrites = dict(category.overwrites) if category else {}
            overwrites[guild.default_role] = discord.PermissionOverwrite(view_channel=False)
            allow = dict(view_channel=True, send_messages=True, read_message_history=True)
            overwrites[interaction.user] = discord.PermissionOverwrite(**allow)
            if member:
                overwrites[member] = discord.PermissionOverwrite(**allow)
            if guild.me:
                overwrites[guild.me] = discord.PermissionOverwrite(**allow, manage_channels=True)
            try:
                channel = await guild.create_text_channel(
                    interview.channel_name(member.name if member else uid), category=category,
                    topic=interview.topic(uid),
                    overwrites=overwrites, reason=f"Interview for {uid}")
            except discord.HTTPException as e:
                return await interaction.followup.send(f"I couldn't create the channel: {e.text}", ephemeral=True)
            app.update(status="interview", interviewBy=str(interaction.user.id),
                       interviewAt=discord.utils.utcnow().isoformat(), interviewChannelId=str(channel.id))
            await _aset(f"lr:app:{uid}", app)
            log = discord.Embed(title="Action Log", color=discord.Color.blurple(),
                                description=f"{interaction.user.mention} opened an interview: {channel.mention}")
            await interaction.message.edit(embeds=[embed, log], view=ReviewView(self, interview=False))
            await interaction.followup.send(f"Interview channel created: {channel.mention}", ephemeral=True)

    async def handle_decision(self, interaction: discord.Interaction, *, accepted: bool):
        # the lock stops two staff clicking at once from posting the intro twice
        async with self._decisions:
            found = await self._application_for(interaction)
            if not found:
                return
            uid, embed, app = found
            if app.get("status") in {"accepted", "denied"}:
                await interaction.message.edit(view=None)
                return await interaction.followup.send(f"This application was already {app['status']}.", ephemeral=True)
            session = await _aget(f"lr:session:{uid}") or {}
            member = await self._member(interaction.guild, uid)
            cfg = (ConfigManager('config.json').load_config() or {})
            notes = []
            if accepted and (cfg.get('applications') or {}).get('grant_role_on_accept', True):
                role = interaction.guild.get_role(self.member_role_id)
                try:
                    if not member:
                        notes.append("They aren't in the server, so no role or intro yet.")
                    elif not role:
                        notes.append("The member role is missing.")
                    else:
                        await member.add_roles(role, reason=f"Den application accepted by {interaction.user}")
                except discord.HTTPException as e:
                    logger.warning("Failed to grant denmate role: %s", e)
                    notes.append("I couldn't give the member role.")
            app.update(status="accepted" if accepted else "denied", decidedBy=str(interaction.user.id),
                       decidedAt=discord.utils.utcnow().isoformat())
            await _aset(f"lr:app:{uid}", app)
            try:
                pushed = await _push_metadata(session, is_member=accepted, submitted=True)
            except Exception as e:
                logger.warning("linked role update failed: %s", e)
                pushed = False
            if not pushed:
                notes.append("Linked role not updated.")
            if accepted and member:
                try:
                    message_id = await self._post_intro_from_application(interaction, uid, app)
                    if message_id:
                        app["introMessageId"] = str(message_id)
                        app["introChannelId"] = str((cfg.get('intro') or {}).get('channel_id') or '')
                        await _aset(f"lr:app:{uid}", app)
                    else:
                        notes.append("No intro channel is configured.")
                except Exception as e:
                    logger.warning("Failed to post intro from application: %s", e)
                    notes.append("I couldn't post the intro.")
            if member:
                try:
                    await member.send("Your application has been accepted! Welcome to The Den!" if accepted
                                      else "Your application was not accepted this time. You can apply again later.")
                except discord.HTTPException:
                    notes.append("Their DMs are closed, so they weren't told.")

            status = "Accepted" if accepted else "Denied"
            log = discord.Embed(title="Action Log", color=discord.Color.green() if accepted else discord.Color.red(),
                                description="\n".join([f"{status} by {interaction.user.mention}.", *notes]))
            await interaction.message.edit(embeds=[embed, log], view=None)
            await interaction.followup.send(" ".join([f"{status} <@{uid}>.", *notes]), ephemeral=True)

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
                embed = self._build_intro_embed(answers, await asyncio.to_thread(_form_questions))
                msg = await channel.send(content=f"Here is {member.mention}'s intro!", embed=embed)
                app["introMessageId"] = str(msg.id)
                app["introChannelId"] = str(channel_id)
                app["introNeedsUpdate"] = False
                await _aset(f"lr:app:{uid}", app)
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
                embed = self._build_intro_embed(answers, await asyncio.to_thread(_form_questions))
                msg = await channel.send(content=f"Here is {member.mention}'s intro!", embed=embed)
                app["introMessageId"] = str(msg.id)
                app["introChannelId"] = str(channel_id)
                app["introNeedsUpdate"] = False
                await _aset(f"lr:app:{uid}", app)
                return True
            return False
        embed = self._build_intro_embed(answers, await asyncio.to_thread(_form_questions))
        content = f"Here is {member.mention}'s intro!" if member else (msg.content or "Intro")
        await msg.edit(content=content, embed=embed)
        app["introNeedsUpdate"] = False
        await _aset(f"lr:app:{uid}", app)
        return True

    async def _review_channel(self):
        channel = self.bot.get_channel(self.review_channel_id) if self.review_channel_id else None
        return channel if isinstance(channel, discord.TextChannel) else None

    async def _post_review(self, uid: str, app: dict, marker):
        channel = await self._review_channel()
        if not channel:
            return
        questions = await asyncio.to_thread(_form_questions)
        embed = self._review_embed(uid, app, questions)
        stamp = app.get("editedAt") or app.get("submittedAt")
        if not marker:
            message = await channel.send(embed=embed, view=ReviewView(self))
        elif isinstance(marker, dict) and marker.get("stamp") != stamp:
            # edited while waiting: update the message so staff approve what will actually be posted
            try:
                message = await channel.fetch_message(int(marker["message"]))
            except discord.NotFound:
                message = await channel.send(embed=embed, view=ReviewView(self))
            else:
                await message.edit(embeds=[embed, *message.embeds[1:]])
        else:
            return
        await _aset(self._pending_key(uid), {"message": str(message.id), "stamp": stamp})
        answers = app.get("answers") or {}
        if answers.get("timezone"):
            try:
                from utils.db_handlers.timezones_db import TimezonesDB
                TimezonesDB().set_timezone(int(uid), answers["timezone"], source="application", overwrite=False)
            except Exception as e:
                logger.warning("could not save the timezone for %s: %s", uid, e)

    async def _poll_applications(self):
        ids = await asyncio.to_thread(store_cmd, "LRANGE", "lr:apps", 0, 499) or []
        ids = list(dict.fromkeys(str(i) for i in ids if str(i).isdigit()))
        apps = await asyncio.to_thread(_get_many, [f"lr:app:{i}" for i in ids])
        markers = await asyncio.to_thread(_get_many, [self._pending_key(i) for i in ids])
        for uid, app, marker in zip(ids, apps, markers):
            try:
                if not app:
                    continue
                if app.get("status") == "accepted" and app.get("introNeedsUpdate"):
                    await self._update_intro_message(app, uid)
                elif app.get("status") in {"submitted", "interview"}:
                    await self._post_review(uid, app, marker)
            except Exception as e:
                logger.warning("application poll failed for %s: %s", uid, e)

    async def _poll_forms(self):
        """Ban appeals and moderator applications: post each new one for staff."""
        channel = await self._review_channel()
        if not channel:
            return
        saved = (await _aget("site:forms") or {}).get("forms") or []
        forms = {**OTHER_FORMS, **{str(f["id"]): str(f.get("name") or f["id"])[:256]
                                  for f in saved if f.get("id") and f["id"] != "den-application"}}
        for form_id, title in forms.items():
            ids = await asyncio.to_thread(store_cmd, "LRANGE", f"lr:forms:{form_id}", 0, 99) or []
            ids = list(dict.fromkeys(str(i) for i in ids if str(i).isdigit()))
            entries = await asyncio.to_thread(_get_many, [f"lr:form:{form_id}:{i}" for i in ids])
            seen = await asyncio.to_thread(_get_many, [f"lr:formseen:{form_id}:{i}" for i in ids])
            for uid, entry, stamp in zip(ids, entries, seen):
                if not entry or entry.get("submittedAt") == stamp:
                    continue
                questions = await asyncio.to_thread(_form_questions, form_id)
                embed = discord.Embed(title=title, color=discord.Color.orange())
                embed.add_field(name="User", value=f"<@{uid}> ({str(entry.get('username', ''))[:80]})", inline=False)
                if entry.get("submittedBy"):
                    embed.add_field(name="Filled in by", value=f"<@{entry['submittedBy']}>", inline=False)
                _fit(embed, [(_label(k, questions), v, False) for k, raw in (entry.get("answers") or {}).items()
                             if (v := _filled(raw))])
                view = _form_view(form_id, uid)
                message = await channel.send(embed=embed, view=view, allowed_mentions=discord.AllowedMentions.none())
                # only the newest message for someone can decide their submission
                await _aset(f"lr:formmsg:{form_id}:{uid}", str(message.id))
                await _aset(f"lr:formseen:{form_id}:{uid}", entry.get("submittedAt"))

    async def decide_form(self, interaction: discord.Interaction, form_id: str, uid: str, *, accepted: bool):
        needed = "ban_members" if form_id == "ban-appeal" else "manage_roles"
        if not interaction.guild or not getattr(interaction.user.guild_permissions, needed):
            return await interaction.response.send_message(
                f"You need {needed.replace('_', ' ').title()} to decide this.", ephemeral=True)
        await interaction.response.defer(ephemeral=True)
        async with self._decisions:
            entry = await _aget(f"lr:form:{form_id}:{uid}")
            newest = await _aget(f"lr:formmsg:{form_id}:{uid}")
            if not entry or str(interaction.message.id) != str(newest):
                return await interaction.followup.send("A newer submission replaced this one.", ephemeral=True)
            if entry.get("status") in {"accepted", "denied"}:
                return await interaction.followup.send(f"This was already {entry['status']}.", ephemeral=True)
            status = "accepted" if accepted else "denied"
            entry.update(status=status, decidedAt=discord.utils.utcnow().isoformat(), decidedBy=str(interaction.user.id))
            await _aset(f"lr:form:{form_id}:{uid}", entry)

        what = OTHER_FORMS.get(form_id, "form").lower()
        notes = []
        try:
            user = self.bot.get_user(int(uid)) or await self.bot.fetch_user(int(uid))
            await user.send(f"Your {what} for The Den was {status}.")
        except discord.HTTPException:
            notes.append("I couldn't DM them. They can see the result on the website.")
        if accepted and form_id == "ban-appeal":
            notes.append(f"This doesn't lift the ban. Use `/unban {uid}`.")

        embed = interaction.message.embeds[0]
        embed.color = discord.Color.green() if accepted else discord.Color.red()
        embed.set_footer(text=f"{status.title()} by {interaction.user}")
        await interaction.message.edit(embed=embed, view=None)
        await interaction.followup.send(" ".join([f"Marked as {status}.", *notes]), ephemeral=True)

    @tasks.loop(seconds=30)
    async def poll(self):
        for step in (self._poll_applications, self._poll_forms):
            try:
                await step()
            except Exception as e:
                logger.warning("application poll failed: %s", e)

    @poll.before_loop
    async def before_poll(self):
        await self.bot.wait_until_ready()

async def setup(bot):
    await bot.add_cog(ApplicationsCog(bot))
