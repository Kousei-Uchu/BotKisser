import asyncio
import json
import pathlib
import re
from types import SimpleNamespace
from unittest.mock import Mock

import discord
from discord.ext import commands

from utils.db_handlers.analytics_db import AnalyticsDB, _serialize_event_value


def run(coro):
    return asyncio.run(coro)


def make_bot():
    bot = commands.Bot(command_prefix="!", intents=discord.Intents.none())
    # A bot that never logged in has no loop attached; dispatch() needs one to schedule handlers.
    bot.loop = asyncio.get_running_loop()
    return bot


def make_journal(tmp_path, bot):
    db = AnalyticsDB(str(tmp_path / "analytics.db"))
    db.attach_dispatch_logger(bot)
    return db


def payloads(db, event_type):
    return [json.loads(e["payload_json"]) for e in db.event_buffer if e["event_type"] == event_type]


def count(db, event_type):
    return sum(1 for e in db.event_buffer if e["event_type"] == event_type)


def discord_event_names():
    root = pathlib.Path(discord.__file__).parent
    found = set()
    for path in root.rglob("*.py"):
        found.update(re.findall(r"dispatch\(\s*['\"]([a-z_]+)['\"]", path.read_text(encoding="utf-8")))
    assert found, "could not find any dispatch() calls - did discord.py's layout change?"
    return found


def sample_args(event):
    if event == "message":
        return (Mock(author=Mock(bot=True)),)  # keeps commands.Bot's default on_message inert
    if event == "command_error":
        return (Mock(), Exception("boom"))
    if event in ("socket_raw_receive", "socket_raw_send"):
        return ('{"op":0}',)
    return ({"id": 1, "guild_id": 2},)


def test_every_discord_event_is_journaled_through_both_dispatch_paths(tmp_path):
    """discord.py dispatches through bot.dispatch AND through ConnectionState; both must be journaled."""
    names = sorted(discord_event_names())

    async def scenario():
        bot = make_bot()
        db = make_journal(tmp_path, bot)
        for name in names:
            bot._connection.dispatch(name, *sample_args(name))  # how gateway events (messages, joins, ...) arrive
            bot.dispatch(name, *sample_args(name))  # how websocket/command/custom events arrive
        for _ in range(5):
            await asyncio.sleep(0)
        counts = {name: count(db, name) for name in names}
        await db.close()
        return counts

    counts = run(scenario())
    wrong = {name: n for name, n in counts.items() if n != 2}
    assert not wrong, f"events not journaled exactly once per dispatch path: {wrong}"


def test_gateway_events_dispatched_by_the_connection_state_are_journaled(tmp_path):
    async def scenario():
        bot = make_bot()
        db = make_journal(tmp_path, bot)
        bot._connection.dispatch("member_join", SimpleNamespace(id=5, name="alice"))
        types = [e["event_type"] for e in db.event_buffer]
        await db.close()
        return types

    assert run(scenario()) == ["member_join"]


def test_attaching_twice_does_not_double_journal(tmp_path):
    async def scenario():
        bot = make_bot()
        db = make_journal(tmp_path, bot)
        db.attach_dispatch_logger(bot)
        bot._connection.dispatch("member_join", {"id": 1})
        bot.dispatch("member_join", {"id": 1})
        total = len(db.event_buffer)
        await db.close()
        return total

    assert run(scenario()) == 2


def test_message_content_and_attachments_are_stored(tmp_path):
    message = SimpleNamespace(
        id=10,
        content="hello from the den",
        author=SimpleNamespace(id=2, name="alice"),
        channel=SimpleNamespace(id=3, name="general"),
        guild=SimpleNamespace(id=4, name="the den"),
        attachments=[SimpleNamespace(filename="cat.png", url="https://cdn.example/cat.png", size=123)],
    )

    async def scenario():
        bot = make_bot()
        db = make_journal(tmp_path, bot)
        bot._connection.dispatch("message", message)
        rows = list(db.event_buffer)
        await db.close()
        return rows

    (row,) = run(scenario())
    payload = json.loads(row["payload_json"])[0]
    assert payload["content"] == "hello from the den"
    assert payload["attachments"][0]["url"] == "https://cdn.example/cat.png"
    assert (row["guild_id"], row["actor_id"], row["channel_id"]) == ("4", "2", "3")


def test_edits_keep_both_versions_of_the_content(tmp_path):
    before = SimpleNamespace(id=1, content="first draft", guild=SimpleNamespace(id=4))
    after = SimpleNamespace(id=1, content="second draft", guild=SimpleNamespace(id=4))

    async def scenario():
        bot = make_bot()
        db = make_journal(tmp_path, bot)
        bot._connection.dispatch("message_edit", before, after)
        rows = payloads(db, "message_edit")
        await db.close()
        return rows

    (values,) = run(scenario())
    assert [v["content"] for v in values] == ["first draft", "second draft"]


def test_raw_payload_fields_are_stored(tmp_path):
    raw = discord.RawMessageDeleteEvent({"id": "11", "channel_id": "22", "guild_id": "33"})

    async def scenario():
        bot = make_bot()
        db = make_journal(tmp_path, bot)
        bot._connection.dispatch("raw_message_delete", raw)
        (row,) = db.event_buffer
        await db.close()
        return row

    row = run(scenario())
    payload = json.loads(row["payload_json"])[0]
    assert (payload["message_id"], payload["channel_id"], payload["guild_id"]) == (11, 22, 33)
    assert (row["guild_id"], row["channel_id"]) == ("33", "22")


def test_gateway_frames_are_summarised_and_never_store_the_token(tmp_path):
    identify = json.dumps({"op": 2, "d": {"token": "SUPERSECRETTOKEN", "intents": 1}})

    async def scenario():
        bot = make_bot()
        db = make_journal(tmp_path, bot)
        bot.dispatch("socket_raw_send", identify)
        bot.dispatch("socket_raw_receive", b"\x01\x02\x03")
        rows = list(db.event_buffer)
        await db.close()
        return rows

    send, receive = run(scenario())
    assert "SUPERSECRETTOKEN" not in send["payload_json"]
    assert json.loads(send["payload_json"]) == [{"type": "str", "size": len(identify), "op": 2}]
    assert json.loads(receive["payload_json"]) == [{"type": "bytes", "size": 3}]


def test_on_error_is_journaled_and_still_reaches_the_original_handler(tmp_path):
    async def scenario():
        bot = make_bot()
        calls = []

        async def original(event_method, *args, **kwargs):
            calls.append(event_method)

        bot.on_error = original
        db = make_journal(tmp_path, bot)
        try:
            raise ValueError("handler blew up")
        except ValueError:
            await bot.on_error("on_message", {"id": 1})
        rows = payloads(db, "error")
        await db.close()
        return calls, rows

    calls, rows = run(scenario())
    assert calls == ["on_message"]
    (values,) = rows
    assert values[0] == "on_message"
    assert "ValueError: handler blew up" in values[-1]["traceback"]


def test_exclude_env_skips_listed_events_on_both_paths(tmp_path, monkeypatch):
    monkeypatch.setenv("BOT_EVENT_LOG_EXCLUDE", "typing, on_socket_event_type")

    async def scenario():
        bot = make_bot()
        db = make_journal(tmp_path, bot)
        for name in ("typing", "socket_event_type", "member_join"):
            bot._connection.dispatch(name, {"id": 1})
            bot.dispatch(name, {"id": 1})
        types = sorted({e["event_type"] for e in db.event_buffer})
        await db.close()
        return types

    assert run(scenario()) == ["member_join"]


def test_events_are_flushed_to_the_event_log_table(tmp_path):
    async def scenario():
        bot = make_bot()
        db = make_journal(tmp_path, bot)
        bot._connection.dispatch("guild_role_create", SimpleNamespace(id=9, name="mods", guild=SimpleNamespace(id=4)))
        await db.flush()
        rows = db.get_event_log(guild_id="4")
        await db.close()
        return rows

    (row,) = run(scenario())
    assert row["event_type"] == "guild_role_create"
    assert json.loads(row["payload_json"])[0]["name"] == "mods"


def test_serializer_handles_discord_value_types():
    assert _serialize_event_value(discord.Permissions(kick_members=True)) == discord.Permissions(kick_members=True).value
    assert _serialize_event_value(discord.Colour(0xFF0000)) == 0xFF0000
    assert _serialize_event_value(b"abc") == {"bytes": 3}
    assert _serialize_event_value(RuntimeError("nope")) == {"error": "RuntimeError", "message": "nope"}
    overwrite = discord.PermissionOverwrite(send_messages=False)
    assert set(_serialize_event_value(overwrite)) == {"allow", "deny"}
    # permission-overwrite dicts are keyed by role/member, which must become their ids
    class Target:
        id = 77

    assert list(_serialize_event_value({Target(): overwrite})) == ["77"]


def test_a_property_that_raises_does_not_lose_the_event(tmp_path):
    class Awkward:
        id = 5
        name = "awkward"

        @property
        def nick(self):
            raise RuntimeError("cannot resolve")

    async def scenario():
        bot = make_bot()
        db = make_journal(tmp_path, bot)
        bot._connection.dispatch("member_update", Awkward(), Awkward())
        types = [e["event_type"] for e in db.event_buffer]
        await db.close()
        return types

    assert run(scenario()) == ["member_update"]
