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
    @ac.describe(debug="For testing: demo lantern progress and the finished-member view")
    @ac.guild_only()
    async def debrief(self, i: discord.Interaction, debug: bool = False):
        # The server only enables the separate demo record for IDs in config.json -> debrief.debug_user_ids.
        self.pending[str(i.user.id)] = ("debrief", "debug" if debug else "debrief")
        await i.response.launch_activity()

    @ac.command(name="debriefpost", description="Post the 12 Days announcement in this channel")
    @ac.guild_only()
    @ac.default_permissions(administrator=True)
    @ac.checks.has_permissions(administrator=True)
    async def debriefpost(self, i: discord.Interaction):
        channel = i.channel
        if channel is None:
            await i.response.send_message("I couldn't find the current channel.", ephemeral=True)
            return

        announcement = discord.Embed(
            title="🏮 The 12 Days of Winter Signal are here!",
            description=(
                "A new lantern in Hearthwild opens each day for 12 days. Solve its riddle to light it; "
                "your progress saves automatically, and you can catch up on earlier lanterns.\n\n"
                "Light all 12 to unlock the path to this year's Den Debrief. Use `/debrief` to open the activity."
            ),
            color=discord.Color.from_rgb(90, 190, 160),
        )
        announcement.set_footer(text="Good luck, and keep the signal burning.")
        try:
            await channel.send(embed=announcement, allowed_mentions=discord.AllowedMentions.none())
        except discord.Forbidden:
            await i.response.send_message(
                "I can't post in this channel. Check my Send Messages and Embed Links permissions.",
                ephemeral=True,
            )
            return
        except discord.HTTPException as exc:
            await i.response.send_message(
                f"Discord couldn't post the announcement: {exc.text or 'request failed'}.",
                ephemeral=True,
            )
            return
        await i.response.send_message(f"Posted the 12 Days announcement in {channel.mention}.", ephemeral=True)


async def setup(bot):
    await bot.add_cog(Debrief(bot))
