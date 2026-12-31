"""Copy the bot's saved time zones to Upstash so the Member Times page can read them."""
import asyncio
import json
import logging
import os
import urllib.request
from datetime import datetime

import discord
from discord import app_commands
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

    @app_commands.command(name="time", description="See the current time for a member")
    @app_commands.describe(member="The member to check")
    async def time_cmd(self, interaction: discord.Interaction, member: discord.Member) -> None:
        row = TimezonesDB().get_timezone(member.id)
        if not row or not row.get("timezone"):
            view = discord.ui.View()
            view.add_item(discord.ui.Button(label="View everyone's timezones", url="https://theden.rens.place/time"))
            await interaction.response.send_message(f"{member.display_name} hasn't set a timezone yet.", ephemeral=True, view=view)
            return
        tz_text = str(row["timezone"])
        zone = parse_zone(tz_text)
        if zone is None:
            view = discord.ui.View()
            view.add_item(discord.ui.Button(label="View everyone's timezones", url="https://theden.rens.place/time"))
            await interaction.response.send_message(f"{member.display_name}'s timezone couldn't be read ({tz_text}).", ephemeral=True, view=view)
            return
        now = datetime.now(zone)
        time_str = now.strftime("%I:%M %p").lstrip("0")
        date_str = now.strftime("%A, %d %B %Y")
        offset = now.strftime("%z")
        offset_fmt = f"UTC{offset[:3]}:{offset[3:]}" if len(offset) == 5 else "UTC"
        tz_label = getattr(zone, "key", None) or tz_text
        embed = discord.Embed(title=f"Time for {member.display_name}", color=discord.Color.blurple())
        embed.add_field(name="Current time", value=f"**{time_str}**\n{date_str}", inline=False)
        embed.add_field(name="Timezone", value=f"{tz_label} ({offset_fmt})", inline=False)
        embed.set_thumbnail(url=member.display_avatar.url)
        view = discord.ui.View()
        view.add_item(discord.ui.Button(label="View everyone's timezones", url="https://theden.rens.place/time"))
        await interaction.response.send_message(embed=embed, ephemeral=True, view=view)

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
