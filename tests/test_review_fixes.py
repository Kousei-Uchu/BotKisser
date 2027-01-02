"""Timed actions, command handling, interview channels and XP."""
import asyncio
import gzip
import json
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, MagicMock

import discord

from cogs import leveling, moderation
from utils import interview
from utils.db_handlers.moderation_db import ModerationDB
from utils.sql_handler import SQLHandler


def _db(tmp_path):
    return ModerationDB(SQLHandler(str(tmp_path / "bot.db")))


def test_clearing_ban_timers_leaves_other_timers(tmp_path):
    db = _db(tmp_path)
    for kind, user in (("ban", 5), ("mute", 5), ("ban", 6)):
        db.add_timed_action(guild_id=1, action_type=kind, end_ts=1.0, user_id=user)
    db.clear_timed_actions(1, 5, "ban")
    left = {(a["type"], a["user_id"]) for a in db.get_expired_actions(2.0)}
    assert left == {("mute", 5), ("ban", 6)}


def test_failed_unban_is_kept_and_missing_ban_is_dropped(tmp_path):
    db = _db(tmp_path)
    db.add_timed_action(guild_id=1, action_type="ban", end_ts=1.0, user_id=5)
    guild = MagicMock()
    guild.unban = AsyncMock(side_effect=RuntimeError("no permission"))
    cog = NS(db=db, bot=NS(get_guild=lambda _: guild), _retry_after={}, config={})
    loop = moderation.Moderation._timed_loop.coro
    asyncio.run(loop(cog))
    asyncio.run(loop(cog))  # backing off, so not tried again yet
    assert guild.unban.await_count == 1 and len(db.get_expired_actions(2.0)) == 1
    guild.unban = AsyncMock(side_effect=discord.NotFound(MagicMock(status=404), "Unknown Ban"))
    cog._retry_after.clear()
    asyncio.run(loop(cog))
    assert db.get_expired_actions(2.0) == []


def test_interview_channels_survive_usernames_with_periods():
    user = NS(id=42, name="fox.tail")
    assert interview.channel_name(user.name) == "interview-foxtail"
    new = NS(name="interview-foxtail", topic=interview.topic(42))
    guild = NS(text_channels=[new], members=[user], get_member=lambda i: user if i == 42 else None)
    assert interview.find_channel(guild, user) is new
    assert interview.find_member(guild, new) is user
    assert interview.find_member(guild, NS(name="interview-foxtail", topic=None)) is user


def test_xp_has_a_cooldown():
    cog = NS(config={}, _last_xp={}, update_user_level=AsyncMock(return_value=(False, 1)))
    message = NS(author=NS(bot=False, id=1), guild=NS(id=2))

    async def twice():
        for _ in range(2):
            await leveling.Leveling.process_message_for_leveling(cog, message)

    asyncio.run(twice())
    assert cog.update_user_level.await_count == 1


def test_rule_review_requests_are_saved(tmp_path, monkeypatch):
    from cogs import rules
    monkeypatch.setattr(rules, "REVIEWS_PATH", tmp_path / "reviews.json")
    cog = rules.RulesCog.__new__(rules.RulesCog)
    cog._save_review(10, {"target": 1})
    assert cog._load_reviews() == {"10": {"target": 1}}
    cog._save_review(10, None)
    assert cog._load_reviews() == {}

    async def persistent():
        view = rules.ReviewRequestView(cog, target=None, rule={}, severity=None, action={}, reason="r", requester=None)
        return view.is_persistent()

    assert asyncio.run(persistent())


def test_old_timers_are_converted_once(tmp_path, monkeypatch):
    import datetime
    import time

    monkeypatch.setenv("TZ", "Australia/Sydney")
    time.tzset()
    try:
        real_end = time.time() + 3600
        naive = datetime.datetime.fromtimestamp(real_end, datetime.timezone.utc).replace(tzinfo=None)
        sql = SQLHandler(str(tmp_path / "bot.db"))
        sql.execute("CREATE TABLE timed_actions (id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER NOT NULL, "
                    "type TEXT NOT NULL, user_id INTEGER, role_id INTEGER, channel_id INTEGER, end_ts REAL NOT NULL)")
        sql.execute("INSERT INTO timed_actions (guild_id, type, user_id, end_ts) VALUES (1, 'ban', 5, ?)",
                    (naive.timestamp(),))  # how it used to be stored
        for _ in range(2):  # a second start must not shift it again
            db = ModerationDB(sql)
            assert abs(db.get_expired_actions(float("inf"))[0]["end_ts"] - real_end) < 1
    finally:
        monkeypatch.undo()
        time.tzset()


def test_backup_restores_what_it_saved_and_skips_sessions(tmp_path):
    from utils import backup

    store = {"wiki:page:a": "text", "wiki:revs:a": ["1", "2"], "lr:form:ban-appeal:5": "{}",
             "lr:session:5": "token", "wiki:lock:a": "x"}

    def cmd(op, key, *args):
        if op == "SCAN":
            prefix = args[1].rstrip("*")  # args: MATCH, pattern, COUNT, n
            return ["0", [k for k in store if k.startswith(prefix)]]
        if op == "TYPE":
            return "list" if isinstance(store[key], list) else "string"
        if op in ("GET", "LRANGE"):
            return store[key]
        if op == "DEL":
            store.pop(key, None)
        elif op == "SET":
            store[key] = args[0]
        elif op == "RPUSH":
            store[key] = list(args)

    path = backup.write(cmd, tmp_path)
    saved = json.loads(gzip.open(path, "rt").read())
    assert set(saved) == {"wiki:page:a", "wiki:revs:a", "lr:form:ban-appeal:5"}
    store.update({"wiki:page:a": "vandalised", "wiki:revs:a": ["3"]})
    assert backup.restore(cmd, saved, "wiki:") == 2
    assert store["wiki:page:a"] == "text" and store["wiki:revs:a"] == ["1", "2"]


def test_only_ban_members_can_decide_an_appeal_and_only_once(monkeypatch):
    from cogs import applications

    store = {"lr:form:ban-appeal:5": {"status": "submitted"}, "lr:formmsg:ban-appeal:5": "9"}

    async def get(key):
        return store.get(key)

    async def put(key, value):
        store[key] = value

    monkeypatch.setattr(applications, "_aget", get)
    monkeypatch.setattr(applications, "_aset", put)

    async def run():
        cog = NS(_decisions=asyncio.Lock(), bot=MagicMock())
        cog.bot.get_user.return_value.send = AsyncMock()
        click = MagicMock()
        click.response.send_message = AsyncMock()
        click.response.defer = AsyncMock()
        click.followup.send = AsyncMock()
        click.message.id = 9
        click.message.edit = AsyncMock()
        decide = applications.ApplicationsCog.decide_form
        click.user.guild_permissions.ban_members = False
        await decide(cog, click, "ban-appeal", "5", accepted=True)
        assert store["lr:form:ban-appeal:5"]["status"] == "submitted"
        click.user.guild_permissions.ban_members = True
        await decide(cog, click, "ban-appeal", "5", accepted=True)
        await decide(cog, click, "ban-appeal", "5", accepted=False)
        assert store["lr:form:ban-appeal:5"]["status"] == "accepted"
        assert "already accepted" in click.followup.send.await_args.args[0]
        click.message.guild.unban.assert_not_called()
        assert applications._form_view("ban-appeal", "5").is_persistent()

    asyncio.run(run())


def test_scores_read_the_way_each_game_counts_them():
    from utils.arcade.card import render, result

    runs = {
        "words": {"scores": [4], "grid": "3/6 ⬛🟨⬛⬛⬛ 🟩🟨⬛⬛🟩 🟩🟩🟩🟩🟩"},
        "deepdive": {"scores": [90, 70, 55, 30, 88, 60, 38]},
        "shoals": {"scores": [7], "grid": "🟩🟩🟩🟩", "bad": 1},
        "anchor": {"scores": [14], "moves": ["rat", "tear", "irate", "retain", "ant"]},
        "ladder": {"scores": [16], "moves": list("abcdefg"), "grid": "7 steps"},
        "echo": {"scores": [3], "moves": ["secret"]},
        "fathom": {"scores": [87], "moves": ["7700"]},
    }
    shown = {game: result(game, run, 5)[:2] for game, run in runs.items()}
    assert shown["words"][0] == "3/6" and shown["deepdive"] == ("4,310 m", "The abyss")
    assert shown["shoals"] == ("4/4", "1 mistake") and shown["ladder"] == ("7 steps", "2 over par")
    assert shown["anchor"] == ("14 points", "5 words, longest 6")
    assert shown["echo"][0] == "3 matches" and shown["fathom"][0] == "87%"
    # nothing anyone typed may appear on a card
    assert "secret" not in str(result("echo", runs["echo"])) and "7700" not in str(result("fathom", runs["fathom"]))
    for game, run in runs.items():
        assert render(game, "today", [("Sam", run)], par=5).getvalue()
