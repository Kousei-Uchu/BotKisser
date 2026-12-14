"""/debrief: opens the Games activity straight into the Den Debrief (server story first, then your own).

It is not an arcade game: nothing lives in games/, so the lobby never lists it, and the App Launcher
still opens the lobby. It only leaves a note in the shared "pending" store that the activity reads
when it signs in, exactly like /play does.
"""
import asyncio
import json
from pathlib import Path

import discord
from discord import app_commands as ac
from discord.ext import commands

from utils.arcade.store import Expiring, load


def tester_ids() -> set[str]:
    """config.json -> debrief.debug_user_ids: the same list the activity server checks before it shows anyone else's page."""
    try:
        cfg = json.loads(Path("config.json").read_text(encoding="utf-8-sig"))
        return {str(x) for x in cfg.get("debrief", {}).get("debug_user_ids", [])}
    except (OSError, ValueError, AttributeError):
        return set()


class Debrief(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.pending = Expiring("pending", 900)  # same Redis keys as the arcade cog uses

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

    @commands.Cog.listener()
    async def on_interaction(self, i: discord.Interaction):
        if (i.data or {}).get("custom_id") == "debrief:launch":
            await self._launch(i)


async def setup(bot):
    await bot.add_cog(Debrief(bot))
