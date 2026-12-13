"""/debrief: opens the Games activity straight into the Den Debrief (server story first, then your own).

It is not an arcade game: nothing lives in games/, so the lobby never lists it, and the App Launcher
still opens the lobby. It only leaves a note in the shared "pending" store that the activity reads
when it signs in, exactly like /play does.
"""
import discord
from discord import app_commands as ac
from discord.ext import commands

from utils.arcade.store import Expiring


class Debrief(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.pending = Expiring("pending", 900)  # same Redis keys as the arcade cog uses

    # the description shows in Discord's command list before the release, so it gives nothing away
    @ac.command(description="See for yourself ✨")
    @ac.describe(debug="For testing")
    @ac.guild_only()
    async def debrief(self, i: discord.Interaction, debug: bool = False):
        # the server only honours "debug" for the IDs in config.json -> debrief.debug_user_ids
        self.pending[str(i.user.id)] = ("debrief", "debug" if debug else "debrief")
        await i.response.launch_activity()


async def setup(bot):
    await bot.add_cog(Debrief(bot))
