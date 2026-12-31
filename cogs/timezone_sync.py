"""Copy the bot's saved time zones to Upstash so the Member Times page can read them."""
import asyncio
import json
import logging
import os
import urllib.request
from datetime import datetime

from discord.ext import commands, tasks

from utils.db_handlers.timezones_db import TimezonesDB
from utils.den_debrief.den_tz import parse_zone

logger = logging.getLogger(__name__)


def zone_name(text):
    """An IANA name the website understands, or None."""
    zone = parse_zone(text)
    if zone is None:
        return None
    if getattr(zone, "key", None):
        return zone.key
    hours = zone.utcoffset(datetime.now()).total_seconds() / 3600
    if hours != int(hours):
        return None
    return f"Etc/GMT{-int(hours):+d}" if hours else "UTC"  # Etc signs are reversed


def push(key, value):
    request = urllib.request.Request(
        os.environ["UPSTASH_REDIS_REST_URL"].strip(),
        data=json.dumps(["SET", key, json.dumps(value)]).encode(),
        headers={"Authorization": f"Bearer {os.environ['UPSTASH_REDIS_REST_TOKEN'].strip()}"},
    )
    urllib.request.urlopen(request, timeout=15).close()


class TimezoneSync(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.sync.start()

    def cog_unload(self):
        self.sync.cancel()

    @tasks.loop(minutes=10)
    async def sync(self):
        try:
            zones = {}
            for user_id, row in TimezonesDB().all_timezones().items():
                # "inferred" zones were guessed, not shared by the member, so they stay private
                name = row["source"] != "inferred" and zone_name(row["timezone"])
                if name:
                    zones[str(user_id)] = name
            await asyncio.to_thread(push, "bot:timezones", zones)

            guild = self.bot.get_guild(int(os.getenv("DISCORD_GUILD_ID") or 1071601574616498248))
            if guild and guild.chunked:  # never publish a partial list: it would hide real members
                members = {
                    str(m.id): {"username": m.name, "name": m.display_name, "avatar": m.display_avatar.replace(size=64).url}
                    for m in guild.members
                    if not m.bot
                }
                await asyncio.to_thread(push, "bot:members", members)
                logger.info("Synced %d members to the website", len(members))
            else:
                logger.warning("Member list not ready, skipped member sync")
            logger.info("Synced %d time zones to the website", len(zones))
        except Exception:
            logger.exception("Time zone sync failed")

    @sync.before_loop
    async def wait_for_members(self):
        await self.bot.wait_until_ready()


async def setup(bot):
    await bot.add_cog(TimezoneSync(bot))
