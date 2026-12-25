"""/debrief: opens the Games activity straight into the Den Debrief (server story first, then your own).

It is not an arcade game: nothing lives in games/, so the lobby never lists it, and the App Launcher
still opens the lobby. It only leaves a note in the shared "pending" store that the activity reads
when it signs in, exactly like /play does.

This cog also owns the in-process debrief renderer (runs on the Pi, no second bot): render on
request and on a Sydney-time schedule (23:45 nightly by default, last run 2026-12-25 23:59 Australia/Sydney).
"""
from __future__ import annotations

import asyncio
import io
import json
import logging
import os
import time
from datetime import datetime, time as dt_time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import discord
from discord import app_commands as ac
from discord.ext import commands

from utils.arcade import winter
from utils.arcade.store import Expiring, cmd, load

log = logging.getLogger(__name__)
SYD = ZoneInfo("Australia/Sydney")


def _env_flag(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() not in {"0", "false", "no", "off"}


def _schedule_enabled() -> bool:
    return _env_flag("DEN_DEBRIEF_SCHEDULE_ENABLED", True)


def _schedule_deploy() -> bool:
    return _env_flag("DEN_DEBRIEF_SCHEDULE_DEPLOY", True)


def _schedule_publish() -> bool:
    return _env_flag("DEN_DEBRIEF_SCHEDULE_PUBLISH", True)


def _daily_time() -> dt_time:
    raw = os.getenv("DEN_DEBRIEF_SCHEDULE_AT", "23:45").strip()
    try:
        h, m = raw.split(":", 1)
        return dt_time(hour=int(h), minute=int(m), tzinfo=SYD)
    except Exception:
        log.warning("Invalid DEN_DEBRIEF_SCHEDULE_AT=%r, using 23:45", raw)
        return dt_time(hour=23, minute=45, tzinfo=SYD)


def _last_scheduled_run() -> datetime:
    raw = os.getenv("DEN_DEBRIEF_LAST_RUN", "2026-12-25 23:59").strip()
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError:
        try:
            dt = datetime.strptime(raw, "%Y-%m-%d %H:%M")
        except ValueError:
            log.warning("Invalid DEN_DEBRIEF_LAST_RUN=%r, using 2026-12-25 23:59", raw)
            dt = datetime(2026, 12, 25, 23, 59)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=SYD)
    return dt.astimezone(SYD)


LAST_SCHEDULED_RUN = _last_scheduled_run()


def tester_ids() -> set[str]:
    """config.json -> debrief.debug_user_ids: the same list the activity server checks before it shows anyone else's page."""
    try:
        cfg = json.loads(Path("config.json").read_text(encoding="utf-8-sig"))
        return {str(x) for x in cfg.get("debrief", {}).get("debug_user_ids", [])}
    except (OSError, ValueError, AttributeError):
        return set()


def personal_link(user_id: str) -> tuple[str | None, str]:
    """(url, "") for this member, or (None, why not). Same gates as the activity: release time, then Hearthwild."""
    rec = load("debrief")
    pages = rec.get("pages")
    if pages is None:
        return None, "There's nothing to send yet."
    raw = rec.get("release")
    if raw:
        release = datetime.fromisoformat(raw)
        if release.tzinfo is None:
            release = release.replace(tzinfo=SYD)
        if datetime.now(SYD) < release:
            return None, f"Not yet. Come back <t:{int(release.timestamp())}:R>."
    if winter.gate_on(rec) and not winter.is_done(user_id):
        return None, "Finish Hearthwild first: run /debrief, then ask me again."
    token = pages.get(user_id)
    if not token:
        return None, "You don't have a personal page in the last render. /debrief still shows the server story."
    try:
        host = Path("data/arcade_host.txt").read_text(encoding="utf-8").strip()
    except OSError:
        host = ""
    if not host:
        return None, "I don't know the site address right now. Please tell an admin."
    base = f"/debrief/{rec['base']}" if rec.get("base") else "/debrief"
    return f"https://{host}{base}/u/{token}.html?guided&track=1", ""


class Debrief(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.pending = Expiring("pending", 900)  # same Redis keys as the arcade cog uses
        self._render_lock = asyncio.Lock()
        self._scheduler_task: asyncio.Task | None = None

    async def cog_load(self):
        if self._scheduler_task is None and _schedule_enabled():
            self._scheduler_task = asyncio.create_task(self._scheduler_loop())
        elif not _schedule_enabled():
            log.info("Debrief scheduler disabled (DEN_DEBRIEF_SCHEDULE_ENABLED=0).")

    async def cog_unload(self):
        if self._scheduler_task is not None:
            self._scheduler_task.cancel()
            self._scheduler_task = None

    async def _launch(self, i: discord.Interaction):
        self.pending[str(i.user.id)] = ("debrief", "debrief")
        await i.response.launch_activity()

    # the description shows in Discord's command list before the release, so it gives nothing away
    @ac.command(description="See for yourself ✨")
    @ac.describe(debug="For testing: demo lantern progress and the finished-member view",
                 member="For testing: open this member's debrief instead of yours")
    @ac.guild_only()
    async def debrief(self, i: discord.Interaction, debug: bool = False, member: discord.User | None = None):
        # The server only enables the debug views for IDs in config.json -> debrief.debug_user_ids (it checks again itself).
        if member is not None:
            if str(i.user.id) not in tester_ids():
                await i.response.send_message("Viewing someone else's debrief is for testers only "
                                              "(config.json: debrief.debug_user_ids).", ephemeral=True)
                return
            pages = (await asyncio.to_thread(load, "debrief")).get("pages") or {}
            if str(member.id) not in pages:
                await i.response.send_message(f"{member.display_name} has no personal page in the last deploy "
                                              "(no messages when it was rendered, or not synced yet).", ephemeral=True)
                return
            self.pending[str(i.user.id)] = ("debrief", f"view:{member.id}")
        else:
            self.pending[str(i.user.id)] = ("debrief", "debug" if debug else "debrief")
        await i.response.launch_activity()

    @ac.command(name="debrieflink", description="DM yourself a link to your page ✨")
    @ac.guild_only()
    async def debrieflink(self, i: discord.Interaction):
        await i.response.defer(ephemeral=True, thinking=True)  # the store is remote: answer Discord first
        url, problem = await asyncio.to_thread(personal_link, str(i.user.id))
        if not url:
            await i.followup.send(problem, ephemeral=True)
            return
        try:
            await i.user.send(f"Here's your Den Debrief: <{url}>\nThis link is just for you. "
                              "Anyone who has it can open your page.")
        except discord.Forbidden:
            await i.followup.send("I couldn't DM you. Turn on direct messages for this server, then try again.",
                                  ephemeral=True)
            return
        await i.followup.send("Sent! Check your DMs.", ephemeral=True)

    @ac.command(name="debriefposter", description="DM yourself your Den Debrief poster 🖼️")
    @ac.guild_only()
    @ac.checks.cooldown(1, 60)
    async def debriefposter(self, i: discord.Interaction):
        await i.response.defer(ephemeral=True, thinking=True)  # rendering takes a while
        url, problem = await asyncio.to_thread(personal_link, str(i.user.id))
        if not url:
            await i.followup.send(problem, ephemeral=True)
            return
        try:
            from utils.den_debrief import poster  # imported here so a missing Playwright can't stop the cog loading
            png = await poster.render(url.split("?")[0])
        except Exception:
            log.exception("Poster render failed")
            await i.followup.send("I couldn't make your poster. Please tell an admin.", ephemeral=True)
            return
        try:
            await i.user.send("Here's your Den Debrief poster ✨",
                              file=discord.File(io.BytesIO(png), filename="den-debrief.png"))
        except discord.Forbidden:
            await i.followup.send("I couldn't DM you. Turn on direct messages for this server, then try again.",
                                  ephemeral=True)
            return
        await i.followup.send("Sent! Check your DMs.", ephemeral=True)

    @debriefposter.error
    async def debriefposter_error(self, i: discord.Interaction, error: ac.AppCommandError):
        if isinstance(error, ac.CommandOnCooldown):
            await i.response.send_message(f"Try again in {error.retry_after:.0f} seconds.", ephemeral=True)
        else:
            log.error("debriefposter failed", exc_info=error)

    @ac.command(name="debriefpost", description="Post a 12 Days launch button in this channel")
    @ac.guild_only()
    @ac.default_permissions(administrator=True)
    @ac.checks.has_permissions(administrator=True)
    async def debriefpost(self, i: discord.Interaction):
        channel = i.channel
        if channel is None:
            await i.response.send_message("I couldn't find the current channel.", ephemeral=True)
            return

        view = discord.ui.View(timeout=None)
        view.add_item(discord.ui.Button(
            label="🏮 Launch the 12 Days",
            style=discord.ButtonStyle.primary,
            custom_id="debrief:launch",
        ))
        try:
            await channel.send(view=view, allowed_mentions=discord.AllowedMentions.none())
        except discord.Forbidden:
            await i.response.send_message(
                "I can't post in this channel. Check my Send Messages permission.",
                ephemeral=True,
            )
            return
        except discord.HTTPException as exc:
            await i.response.send_message(
                f"Discord couldn't post the announcement: {exc.text or 'request failed'}.",
                ephemeral=True,
            )
            return
        await i.response.send_message(f"Posted the 12 Days launch button in {channel.mention}.", ephemeral=True)

    @ac.command(name="debrief_refresh", description="Force-reload every open debrief window (admin only)")
    @ac.guild_only()
    @ac.default_permissions(administrator=True)
    @ac.checks.has_permissions(administrator=True)
    async def debrief_refresh(self, i: discord.Interaction):
        await i.response.defer(ephemeral=True, thinking=True)
        try:
            await asyncio.to_thread(cmd, "SET", "arc:debrief_reload", str(time.time_ns()), "EX", 600)  # gone after 10 minutes
        except Exception as e:
            log.exception("Debrief refresh failed")
            await i.followup.send(f"Couldn't send the refresh: {e}", ephemeral=True)
            return
        await i.followup.send("Refresh sent. Open debrief windows will reload within about 40 seconds.",
                              ephemeral=True)

    @ac.command(name="debrief_render", description="Render the Den Debrief now (admin only)")
    @ac.describe(publish="Stage the result for the activity store (default: yes)",
                 deploy_site="Also run a full Vercel deploy so static pages go live (default: yes)",
                 render_only="Rebuild pages from the DB only; no Discord crawl (default: no)",
                 year="Debrief year (default: configured/current year)",
                 rescan_days="Re-read this many recent days during crawl to catch late reactions/edits (default: 7)",
                 review="Before rendering, review sensitive channels and each stat's words in your DMs (default: no)",
                 help="Show usage help instead of rendering")
    @ac.guild_only()
    @ac.default_permissions(administrator=True)
    @ac.checks.has_permissions(administrator=True)
    async def debrief_render(self, i: discord.Interaction, publish: bool = True, deploy_site: bool = True,
                             render_only: bool = False, year: int | None = None, rescan_days: int | None = None,
                             review: bool = False, help: bool = False):
        if help:
            msg = (
                "**/debrief_render guide**\n"
                "• Default (no args): crawl new messages + re-scan last 7 days, render, stage, deploy.\n"
                "• `render_only:true` — rebuild pages from existing DB only (no Discord crawl).\n"
                "• `rescan_days:366` — full-year re-scan (use a big number to re-read the whole year).\n"
                "• `rescan_days:7` — normal recent re-scan (default).\n"
                "• `year:2026` — set debrief year.\n"
                "• `publish:false` — skip staging to arcade store.\n"
                "• `deploy_site:false` — skip Vercel deploy (still renders/stages unless publish is false).\n"
                "• `review:true` — before rendering, walk through the sensitive-channel list and the words each stat "
                "would show (DMs); tick any that must not be used. Choices are saved for every later render.\n"
                "Examples:\n"
                "• Fresh full-year crawl+render: `/debrief_render rescan_days:366`\n"
                "• Re-scan last 7 days (default) + render: `/debrief_render`\n"
                "• Re-render only (no crawl): `/debrief_render render_only:true`\n"
                "• Re-render after reviewing words/channels: `/debrief_render render_only:true review:true`"
            )
            await i.response.send_message(msg, ephemeral=True)
            return
        if self._render_lock.locked():
            await i.response.send_message("A debrief render is already running.", ephemeral=True)
            return
        if rescan_days is not None and rescan_days < 0:
            await i.response.send_message("rescan_days must be 0 or greater.", ephemeral=True)
            return
        await i.response.defer(ephemeral=True, thinking=True)
        try:
            result = await self._run_render(publish=publish, deploy_site=deploy_site, render_only=render_only,
                                            year=year, rescan_days=rescan_days,
                                            review_hook=self._review_hook(i) if review else None)
        except Exception as e:
            log.exception("Debrief render failed")
            await i.followup.send(f"Debrief render failed: {e}", ephemeral=True)
            return
        if not result.get("ok"):
            await i.followup.send(f"Debrief render did not complete: {result.get('reason', 'unknown')}", ephemeral=True)
            return
        msg = (f"Debrief rendered for guild {result['guild']} ({result['year']}). "
               f"Pages: {result['pages']}. Output: `{result['out']}`.")
        if result.get("staged"):
            msg += " Staged to store."
        elif result.get("stage_error"):
            msg += f" Store staging failed: {result['stage_error'][:300]}"
        if result.get("deployed"):
            msg += " Vercel deploy finished."
        elif result.get("deploy_error"):
            msg += f" Vercel deploy failed: {result['deploy_error'][:300]}"
        await i.followup.send(msg, ephemeral=True)

    async def _run_render(self, *, publish: bool = True, deploy_site: bool = False, scheduled: bool = False,
                          render_only: bool = False, year: int | None = None, rescan_days: int | None = None,
                          review_hook=None) -> dict:
        async with self._render_lock:
            log.info("Debrief render starting (scheduled=%s publish=%s deploy_site=%s render_only=%s year=%s rescan_days=%s)",
                     scheduled, publish, deploy_site, render_only, year, rescan_days)
            opts = dict(render_only=render_only, publish=publish, deploy_site=deploy_site, year=year,
                        rescan_days=rescan_days)
            if review_hook is None:  # separate process: the bot stays responsive and DMs progress
                from utils.den_debrief.process import render_in_process
                result = await render_in_process(self.bot, **opts)
            else:  # the DM review needs the live interaction, so it stays in the bot
                from utils.den_debrief.runner import render_debrief
                result = await render_debrief(self.bot, review_hook=review_hook, **opts)
            log.info("Debrief render finished: %s", {k: v for k, v in result.items() if k != "deploy_output"})
            return result

    @staticmethod
    def _review_hook(i: discord.Interaction):
        """Hook that runs the review walkthrough in the admin's DMs (see utils/den_debrief/review_discord.py)."""
        from utils.den_debrief.runner import _ensure_import_path
        _ensure_import_path()
        from utils.den_debrief.review_discord import make_hook  # type: ignore
        return make_hook(i)

    def _next_run(self, now: datetime) -> datetime | None:
        last = _last_scheduled_run()
        now = now.astimezone(SYD)
        if now > last:
            return None
        sched = _daily_time()
        today_run = now.replace(hour=sched.hour, minute=sched.minute, second=0, microsecond=0)
        tomorrow_run = today_run + timedelta(days=1)
        candidates = [c for c in (today_run, tomorrow_run, last) if c > now and c <= last]
        # Also allow the final run even if it's the same moment/day as a daily run.
        if last > now and last not in candidates:
            # last is after now but maybe filtered oddly; keep safe.
            pass
        return min(candidates) if candidates else None

    async def _scheduler_loop(self):
        await self.bot.wait_until_ready()
        while not self.bot.is_closed():
            now = datetime.now(SYD)
            last = _last_scheduled_run()
            nxt = self._next_run(now)
            if nxt is None:
                log.info("Debrief scheduler finished (past final run %s).", last.isoformat())
                return
            wait_s = max(0.0, (nxt - datetime.now(SYD)).total_seconds())
            log.info("Debrief next scheduled render at %s (in %.0fs).", nxt.isoformat(), wait_s)
            try:
                await asyncio.sleep(wait_s)
            except asyncio.CancelledError:
                return
            now = datetime.now(SYD)
            last = _last_scheduled_run()
            if now > last + timedelta(minutes=5):
                return
            try:
                await self._run_render(
                    publish=_schedule_publish(),
                    deploy_site=_schedule_deploy(),
                    scheduled=True,
                )
            except asyncio.CancelledError:
                return
            except Exception:
                log.exception("Scheduled debrief render failed")

    @commands.Cog.listener()
    async def on_interaction(self, i: discord.Interaction):
        if (i.data or {}).get("custom_id") == "debrief:launch":
            await self._launch(i)


async def setup(bot):
    await bot.add_cog(Debrief(bot))
