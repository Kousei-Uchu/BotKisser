"""DM each member a New Year greeting as their own clock reaches midnight, catching up on any missed in January."""
import asyncio
import logging
import os
from datetime import datetime, timedelta, timezone

import discord
from discord.ext import commands, tasks

from utils.db_handlers.timezones_db import TimezonesDB
from utils.den_debrief.den_tz import parse_zone

logger = logging.getLogger(__name__)
# no saved time zone: wait until it is the new year everywhere, so the greeting is never early
LAST_ZONE = timezone(timedelta(hours=-12))
LOG_CHANNEL_ID = 1482327315756220486


def due_year(now, zone, joined_at=None):
    """The year to greet someone for right now, or None."""
    local = now.astimezone(zone)
    if local.month != 1:
        return None
    midnight = datetime(local.year, 1, 1, tzinfo=zone)
    if joined_at and joined_at > midnight:  # joined after their new year began
        return None
    return local.year


class NewYear(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.db = TimezonesDB()
        self.db.execute("CREATE TABLE IF NOT EXISTS new_year_dms (user_id INTEGER, year INTEGER, PRIMARY KEY (user_id, year))")
        self.greet.start()

    def cog_unload(self):
        self.greet.cancel()

    @tasks.loop(minutes=1)
    async def greet(self):
        try:
            await self.send_due(datetime.now(timezone.utc))
        except Exception:
            logger.exception("New Year greetings failed")

    async def log(self, text):
        """Post to the log channel. A problem here must never stop or repeat the greetings."""
        try:
            channel = self.bot.get_channel(LOG_CHANNEL_ID) or await self.bot.fetch_channel(LOG_CHANNEL_ID)
            await channel.send(text, allowed_mentions=discord.AllowedMentions.none())
        except discord.DiscordException as e:
            logger.warning("Could not write to the New Year log channel: %s", e)

    async def send_due(self, now):
        guild = self.bot.get_guild(int(os.getenv("DISCORD_GUILD_ID") or 1071601574616498248))
        if now.month not in (12, 1) or not guild or not guild.chunked:
            return
        zones = self.db.all_timezones()
        sent = {(r["user_id"], r["year"]) for r in self.db.fetchall("SELECT user_id, year FROM new_year_dms")}
        for member in guild.members:
            if member.bot:
                continue
            zone = parse_zone((zones.get(member.id) or {}).get("timezone")) or LAST_ZONE
            year = due_year(now, zone, member.joined_at)
            if not year or (member.id, year) in sent:
                continue
            result = f"✅ Sent the {year} New Year DM to {member.mention} (`{member.id}`)"
            try:
                await member.send(f"Happy New Year {member.mention}! Best wishes from The Den <3")
            except discord.Forbidden:  # DMs closed: don't keep knocking
                result = f"❌ Couldn't DM {member.mention} (`{member.id}`): their DMs are closed to the bot"
            except discord.HTTPException as e:  # likely rate limited: try again next minute
                logger.warning("New Year DMs paused: %s", e)
                await self.log(f"⚠️ New Year DMs paused at {member.mention} (`{member.id}`), retrying in a minute: {e}")
                return
            self.db.execute("INSERT OR IGNORE INTO new_year_dms (user_id, year) VALUES (?, ?)", (member.id, year))
            await self.log(result)
            await asyncio.sleep(2)  # go gently, Discord dislikes bursts of DMs

    @greet.before_loop
    async def wait_until_ready(self):
        await self.bot.wait_until_ready()


async def setup(bot):
    await bot.add_cog(NewYear(bot))
