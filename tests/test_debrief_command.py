import asyncio
from unittest.mock import AsyncMock, Mock

import discord

from cogs.debrief import Debrief


def test_debrief_launcher_remains_and_announcement_command_is_registered():
    cog = Debrief(Mock())
    commands = {command.name: command for command in cog.get_app_commands()}

    assert "debrief" in commands
    assert "debriefpost" in commands
    assert commands["debriefpost"].default_permissions.administrator


def test_debrief_announcement_posts_in_the_current_channel_without_pinging():
    cog = Debrief(Mock())
    channel = Mock(mention="#announcements")
    channel.send = AsyncMock()
    interaction = Mock(channel=channel)
    interaction.response.send_message = AsyncMock()

    asyncio.run(Debrief.debriefpost.callback(cog, interaction))

    channel.send.assert_awaited_once()
    embed = channel.send.await_args.kwargs["embed"]
    assert "12 Days of Winter Signal" in embed.title
    assert "all 12" in embed.description
    assert "`/debrief`" in embed.description
    allowed_mentions = channel.send.await_args.kwargs["allowed_mentions"]
    assert not allowed_mentions.everyone and not allowed_mentions.users
    assert not allowed_mentions.roles and not allowed_mentions.replied_user
    interaction.response.send_message.assert_awaited_once_with(
        "Posted the 12 Days announcement in #announcements.",
        ephemeral=True,
    )
