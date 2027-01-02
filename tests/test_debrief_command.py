import asyncio
from unittest.mock import AsyncMock, Mock

import discord

from cogs.debrief import Debrief


def test_debrief_launcher_and_12_days_button_command_are_registered():
    cog = Debrief(Mock())
    commands = {command.name: command for command in cog.get_app_commands()}

    assert "debrief" in commands
    assert commands["debrief-admin"].get_command("post")
    assert commands["debrief-admin"].default_permissions.administrator


def test_debriefpost_posts_only_a_12_days_launch_button():
    cog = Debrief(Mock())
    channel = Mock(mention="#announcements")
    channel.send = AsyncMock()
    interaction = Mock(channel=channel)
    interaction.response.send_message = AsyncMock()

    asyncio.run(Debrief.debriefpost.callback(cog, interaction))

    channel.send.assert_awaited_once()
    kwargs = channel.send.await_args.kwargs
    assert "content" not in kwargs
    assert "embed" not in kwargs
    button, = kwargs["view"].children
    assert button.label == "🏮 Launch the 12 Days"
    assert button.custom_id == "debrief:launch"
    assert not kwargs["allowed_mentions"].everyone
    interaction.response.send_message.assert_awaited_once_with(
        "Posted the 12 Days launch button in #announcements.",
        ephemeral=True,
    )


def test_12_days_button_launches_the_activity():
    cog = Debrief(Mock())
    cog.pending = {}
    interaction = Mock(data={"custom_id": "debrief:launch"})
    interaction.user.id = 123
    interaction.response.launch_activity = AsyncMock()

    asyncio.run(Debrief.on_interaction(cog, interaction))

    assert cog.pending["123"] == ("debrief", "debrief")
    interaction.response.launch_activity.assert_awaited_once_with()


def _interaction(user_id=1):
    i = Mock()
    i.user.id = user_id
    i.response.send_message = AsyncMock()
    i.response.launch_activity = AsyncMock()
    return i


def _run(cog, i, **kw):
    asyncio.run(Debrief.debrief.callback(cog, i, **kw))


def test_member_option_is_for_testers_and_needs_a_page(monkeypatch):
    import cogs.debrief as d
    cog = Debrief(Mock())
    cog.pending = {}
    monkeypatch.setattr(d, "tester_ids", lambda: {"9"})
    monkeypatch.setattr(d, "load", lambda name: {"pages": {"2": "tok"}})
    target = Mock(id=2, display_name="Sam")

    i = _interaction(1)                                   # not a tester: refused, nothing launched
    _run(cog, i, member=target)
    i.response.launch_activity.assert_not_awaited()
    assert "testers only" in i.response.send_message.await_args.args[0] and cog.pending == {}

    i = _interaction(9)                                   # tester, member has a page: launches with view:<id>
    _run(cog, i, member=target)
    i.response.launch_activity.assert_awaited_once()
    assert cog.pending["9"] == ("debrief", "view:2")

    i = _interaction(9)                                   # tester, member has no page: says so
    _run(cog, i, member=Mock(id=3, display_name="Lee"))
    i.response.launch_activity.assert_not_awaited()
    assert "no personal page" in i.response.send_message.await_args.args[0]

    i = _interaction(5)                                   # no member given: the usual launch, untouched
    _run(cog, i)
    assert cog.pending["5"] == ("debrief", "debrief")
