import asyncio
import logging
import os

import discord
from discord import app_commands
from discord.ext import commands, tasks

from utils import backup
from utils.arcade.store import cmd as store_cmd
from utils.config_manager import ConfigManager
from utils.sql_handler import SQLHandler
from utils.db_handlers.moderation_db import ModerationDB
from utils.db_handlers.analytics_db import AnalyticsDB

log = logging.getLogger(__name__)


class Maintenance(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

        self.bot_sql = SQLHandler("data/bot.db")
        self.mod_db = ModerationDB(self.bot_sql)

        self.analytics_db = AnalyticsDB()
        self.archive_days = int(os.getenv("BOT_LOG_ARCHIVE_DAYS", "30"))
        self.archive_dir = os.getenv("BOT_LOG_ARCHIVE_DIR", "data/archives/analytics")

    async def cog_load(self):
        if not self.auto_archive_logs.is_running():
            self.auto_archive_logs.start()
        if not self.backup_store.is_running():
            self.backup_store.start()

    async def cog_unload(self):
        if self.auto_archive_logs.is_running():
            self.auto_archive_logs.cancel()
        self.backup_store.cancel()

    @tasks.loop(hours=24)
    async def backup_store(self):
        """A daily copy of the wiki, forms and applications, which only live in Upstash."""
        try:
            path = await asyncio.to_thread(backup.write, store_cmd)
            if path:
                log.info("Store backed up to %s", path)
        except Exception:
            log.warning("Store backup failed", exc_info=True)

    @tasks.loop(hours=24)
    async def auto_archive_logs(self):
        """Condense bot log data older than N days into zstd JSONL archives."""
        try:
            deleted = await asyncio.to_thread(
                self.analytics_db.cleanup_old_entries,
                self.archive_days,
                self.archive_dir,
            )
            if deleted:
                log.info("Archived/condensed old bot data: %s rows (>%sd) -> %s",
                         deleted, self.archive_days, self.archive_dir)
        except Exception:
            log.exception("Automatic log archive failed")

    @auto_archive_logs.before_loop
    async def before_auto_archive_logs(self):
        await self.bot.wait_until_ready()


    @app_commands.default_permissions(manage_guild=True)
    @app_commands.guild_only()
    @app_commands.command(
        name="cleanup_db",
        description="Clean up old entries from the database"
    )
    async def cleanup_db(self, interaction: discord.Interaction):


        await interaction.response.defer(ephemeral=True)

        warn_deleted = self.mod_db.cleanup_warnings_duplicates()
        modlog_deleted = self.mod_db.cleanup_modlogs_duplicates()
        status_deleted = await asyncio.to_thread(
            self.analytics_db.cleanup_old_entries,
            self.archive_days,
            self.archive_dir,
        )

        total_deleted = (
            warn_deleted +
            modlog_deleted +
            status_deleted
        )

        await interaction.followup.send(
            f"🧹 Database cleanup complete.\n"
            f"- Warning duplicates removed: {warn_deleted}\n"
            f"- Modlog duplicates removed: {modlog_deleted}\n"
            f"- Old analytics entries archived+removed: {status_deleted}\n"
            f"- Archive dir: `{self.archive_dir}` (>{self.archive_days}d, zstd jsonl)\n"
            f"- Total deleted: {total_deleted}"
        )


async def setup(bot):
    await bot.add_cog(Maintenance(bot))