import asyncio
import json
import logging
import os
import sys
from pathlib import Path

from discord.ext import commands, tasks

from utils.site.sync import sync_site, GENERATED_JSON

logger = logging.getLogger(__name__)


class SiteSync(commands.Cog):
    """Watch Discord/config changes and sync site content when needed."""

    def __init__(self, bot):
        self.bot = bot
        self._dirty = False
        self._reason = ""
        self._deploy_running = False
        self.enabled = os.getenv("SITE_AUTO_SYNC", "1").strip().lower() not in {"0", "false", "no", "off"}
        self.deploy_enabled = os.getenv("SITE_AUTO_DEPLOY", "0").strip().lower() in {"1", "true", "yes", "on"}
        self.debounce_seconds = int(os.getenv("SITE_AUTO_SYNC_DEBOUNCE_SECONDS", "300"))
        self._pending_since = None
        if self.enabled:
            self._loop.start()

    def cog_unload(self):
        if self._loop.is_running():
            self._loop.cancel()

    def _mark_dirty(self, reason: str):
        self._dirty = True
        self._reason = reason
        if self._pending_since is None:
            self._pending_since = asyncio.get_running_loop().time()

    @commands.Cog.listener()
    async def on_member_join(self, _member):
        self._mark_dirty("member_join")

    @commands.Cog.listener()
    async def on_member_remove(self, _member):
        self._mark_dirty("member_remove")

    @commands.Cog.listener()
    async def on_guild_update(self, before, after):
        if getattr(before, "icon", None) != getattr(after, "icon", None) or before.name != after.name:
            self._mark_dirty("guild_update")

    @tasks.loop(seconds=60)
    async def _loop(self):
        if not self._dirty or self._pending_since is None:
            return
        now = asyncio.get_running_loop().time()
        if now - self._pending_since < self.debounce_seconds:
            return
        reason = self._reason
        self._dirty = False
        self._reason = ""
        self._pending_since = None
        await self._sync_and_maybe_deploy(reason)

    @_loop.before_loop
    async def _before_loop(self):
        await self.bot.wait_until_ready()

    async def _sync_and_maybe_deploy(self, reason: str):
        def meaningful():
            # ignore the timestamp, which changes on every sync and would redeploy every time
            try:
                data = json.loads(GENERATED_JSON.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                return None
            data.pop("generatedAt", None)
            return data

        before = meaningful()
        try:
            await asyncio.to_thread(sync_site, self.bot)
        except Exception:
            logger.exception("Site auto-sync failed (%s)", reason)
            return
        if meaningful() == before:
            return
        logger.info("Site content synced (%s)", reason)
        if not self.deploy_enabled or self._deploy_running:
            return
        self._deploy_running = True
        try:
            proc = await asyncio.create_subprocess_exec(
                os.getenv("PYTHON") or sys.executable, "-m", "utils.site.deploy",
                cwd=str(Path(__file__).resolve().parents[1]),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
            )
            out, _ = await proc.communicate()
            if proc.returncode == 0:
                logger.info("Site auto-deploy completed (%s)", reason)
            else:
                tail = (out or b"")[-1000:].decode("utf-8", errors="ignore")
                logger.warning("Site auto-deploy failed (%s): %s", reason, tail)
        except Exception:
            logger.exception("Site auto-deploy failed (%s)", reason)
        finally:
            self._deploy_running = False


async def setup(bot):
    await bot.add_cog(SiteSync(bot))
