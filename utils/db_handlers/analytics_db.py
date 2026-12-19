import asyncio
import datetime
import json
import logging
import os
import re
import traceback
from enum import Enum
from pathlib import Path
from typing import Any

import discord

from utils.sql_handler import SQLHandler
from utils.log_archive import archive_name, iter_archives, iter_jsonl_zst, write_jsonl_zst


logger = logging.getLogger(__name__)
_EVENT_FIELDS = (
    "id", "name", "display_name", "global_name", "mention", "content",
    "created_at", "edited_at", "joined_at", "guild_id", "channel_id",
    "user_id", "member_id", "target_id", "message_id", "type", "status",
    "title", "description", "topic", "nsfw", "slowmode_delay", "bitrate",
    "user_limit", "position", "colour", "mentionable", "hoist", "reason",
    "url", "filename", "size", "content_type", "height", "width", "flags",
    "pinned", "jump_url", "webhook_id", "author", "user", "member",
    "channel", "guild", "target", "role", "roles", "attachments", "embeds",
    "emoji", "reaction", "activity", "activities", "permissions",
    "overwrites", "before", "after", "data", "options", "values",
)
_SENSITIVE_EVENT_KEY = re.compile(r"(token|secret|password|credential|session.?id|authorization)", re.I)

# Attributes serialised on top of _EVENT_FIELDS. Scalars and small collections only: never the
# member / channel / emoji lists of a guild, which would bloat every row that mentions one.
_EXTRA_EVENT_FIELDS = (
    "message", "nick", "pending", "timed_out_until", "premium_since", "avatar", "banner", "icon",
    "splash", "owner_id", "afk_channel", "afk_timeout", "verification_level",
    "explicit_content_filter", "default_notifications", "mfa_level", "system_channel",
    "rules_channel", "public_updates_channel", "preferred_locale", "premium_tier",
    "premium_subscription_count", "vanity_url_code", "features", "nsfw_level", "category_id",
    "parent_id", "archived", "locked", "archive_timestamp", "auto_archive_duration",
    "applied_tags", "invitable", "member_count", "message_count", "rtc_region",
    "video_quality_mode", "color", "managed", "unicode_emoji", "code", "uses", "max_uses",
    "max_age", "temporary", "inviter", "deaf", "mute", "self_deaf", "self_mute", "self_stream",
    "self_video", "suppress", "afk", "requested_to_speak_at", "privacy_level", "start_time",
    "end_time", "location", "entity_type", "creator", "user_count", "volume", "available",
    "mentions", "stickers", "reference", "count", "me", "burst", "media", "text", "vote_count",
    "action", "extra", "changes", "sku_id", "sku_ids", "entitlement_ids", "starts_at", "ends_at",
    "deleted", "consumed", "current_period_start", "current_period_end", "canceled_at",
    "animation_type", "animation_id", "sound", "creator_id", "trigger", "actions", "enabled",
    "account", "application", "recipients", "locale", "custom_id", "qualified_name", "prefix",
    "invoked_with", "command",
)
# Plain data classes whose public __slots__ are all worth keeping (raw gateway payloads, automod).
_SLOT_EVENT_MODULES = frozenset({"discord.raw_models", "discord.automod"})
# Gateway frames are summarised, never stored (see _summarize_socket_frame).
_SOCKET_FRAME_EVENTS = frozenset({"socket_raw_receive", "socket_raw_send"})


def _event_fields(value):
    fields = list(_EVENT_FIELDS) + list(_EXTRA_EVENT_FIELDS)
    if type(value).__module__ in _SLOT_EVENT_MODULES:
        for klass in type(value).__mro__:
            declared = getattr(klass, "__slots__", ())
            if isinstance(declared, str):
                declared = (declared,)
            fields.extend(name for name in declared if not name.startswith("_"))
    return list(dict.fromkeys(fields))  # de-duplicated, order kept


def _summarize_socket_frame(frame):
    """Keep only size and opcode of a raw gateway frame.

    A sent frame can be the IDENTIFY payload, which carries the bot token, and received frames
    only repeat events that are already journaled in parsed form.
    """
    summary = {"type": type(frame).__name__, "size": len(frame) if hasattr(frame, "__len__") else None}
    if isinstance(frame, str):
        try:
            opcode = json.loads(frame).get("op")
        except Exception:
            opcode = None
        if isinstance(opcode, int):
            summary["op"] = opcode
    return summary


def _excluded_event_types():
    """Event names listed in BOT_EVENT_LOG_EXCLUDE (e.g. "typing,presence_update") are not journaled."""
    names = set()
    for item in os.getenv("BOT_EVENT_LOG_EXCLUDE", "").split(","):
        item = item.strip().lower()
        if item.startswith("on_"):
            item = item[3:]
        if item:
            names.add(item)
    return frozenset(names)


def _serialize_event_value(value: Any, depth: int = 0) -> Any:
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, datetime.datetime):
        return value.isoformat()
    if isinstance(value, Enum):
        return value.name
    if isinstance(value, (bytes, bytearray)):
        return {"bytes": len(value)}
    if isinstance(value, discord.Asset):
        return value.url
    if isinstance(value, discord.Colour):
        return value.value
    if isinstance(value, (discord.Permissions, discord.flags.BaseFlags)):
        return value.value
    if isinstance(value, discord.PermissionOverwrite):
        allow, deny = value.pair()
        return {"allow": allow.value, "deny": deny.value}
    if isinstance(value, BaseException):
        return {"error": type(value).__name__, "message": str(value)}
    if depth >= 3:
        identifier = getattr(value, "id", None)
        return {"id": str(identifier)} if identifier is not None else str(value)
    if isinstance(value, dict):
        return {
            str(getattr(key, "id", key)): _serialize_event_value(item, depth + 1)
            for key, item in value.items()
            if not _SENSITIVE_EVENT_KEY.search(str(key))
        }
    if isinstance(value, (list, tuple, set)):
        return [_serialize_event_value(item, depth + 1) for item in value]

    if isinstance(value, discord.audit_logs.AuditLogDiff):
        return _serialize_event_value(dict(iter(value)), depth + 1)

    to_dict = getattr(value, "to_dict", None)
    if callable(to_dict):
        try:
            converted = to_dict()
        except Exception:
            converted = None
        if isinstance(converted, dict):
            return _serialize_event_value(converted, depth + 1)

    result = {}
    for field in _event_fields(value):
        if _SENSITIVE_EVENT_KEY.search(field):
            continue
        try:
            item = getattr(value, field)
        except Exception:  # a property that cannot be resolved must not lose the whole event
            continue
        if item is not None and not callable(item):
            result[field] = _serialize_event_value(item, depth + 1)
    if not result:
        identifier = getattr(value, "id", None)
        return {"id": str(identifier)} if identifier is not None else str(value)
    result["object_type"] = type(value).__name__
    return result


class AnalyticsDB:

    FLUSH_INTERVAL = 5

    def __init__(self, db_path="data/analytics.db"):
        self.db = SQLHandler(db_path)

        self.message_buffer = []
        self.status_buffer  = []
        self.game_buffer    = []
        self.event_buffer   = []

        self._init_tables()
        self._init_indexes()

        self.flush_task = asyncio.create_task(self._flush_worker())

    # ------------------------
    # TABLES
    # ------------------------

    def _init_tables(self):
        self.db.execute("""
        CREATE TABLE IF NOT EXISTS users (
            guild_id      TEXT,
            user_id       TEXT,
            message_count INTEGER DEFAULT 0,
            last_active   TEXT,
            online_time   REAL DEFAULT 0,
            last_seen     TEXT,
            PRIMARY KEY (guild_id, user_id)
        )
        """)

        self.db.execute("""
        CREATE TABLE IF NOT EXISTS channel_activity (
            guild_id   TEXT,
            user_id    TEXT,
            channel_id TEXT,
            count      INTEGER DEFAULT 0,
            PRIMARY KEY (guild_id, user_id, channel_id)
        )
        """)

        self.db.execute("""
        CREATE TABLE IF NOT EXISTS user_hours (
            guild_id TEXT,
            user_id  TEXT,
            hour     INTEGER,
            count    INTEGER DEFAULT 0,
            PRIMARY KEY (guild_id, user_id, hour)
        )
        """)

        self.db.execute("""
        CREATE TABLE IF NOT EXISTS server_hours (
            guild_id TEXT,
            hour     INTEGER,
            count    INTEGER DEFAULT 0,
            PRIMARY KEY (guild_id, hour)
        )
        """)

        self.db.execute("""
        CREATE TABLE IF NOT EXISTS status_changes (
            guild_id    TEXT,
            user_id     TEXT,
            timestamp   TEXT,
            from_status TEXT,
            to_status   TEXT
        )
        """)

        self.db.execute("""
        CREATE TABLE IF NOT EXISTS games (
            guild_id TEXT,
            user_id  TEXT,
            game     TEXT,
            count    INTEGER DEFAULT 0,
            PRIMARY KEY (guild_id, user_id, game)
        )
        """)
        self.db.execute("""
        CREATE TABLE IF NOT EXISTS event_log (
            event_id   INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id   TEXT,
            event_type TEXT NOT NULL,
            occurred_at TEXT NOT NULL,
            actor_id   TEXT,
            target_id  TEXT,
            channel_id TEXT,
            payload_json TEXT NOT NULL
        )
        """)
        # SQLHandler.execute() already commits; no extra commit() needed

    # ------------------------
    # INDEXES
    # ------------------------

    def _init_indexes(self):
        self.db.execute("CREATE INDEX IF NOT EXISTS idx_users_messages    ON users(message_count)")
        self.db.execute("CREATE INDEX IF NOT EXISTS idx_users_last_active ON users(last_active)")
        self.db.execute("CREATE INDEX IF NOT EXISTS idx_channel_activity  ON channel_activity(channel_id)")
        self.db.execute("CREATE INDEX IF NOT EXISTS idx_games             ON games(game)")
        self.db.execute("CREATE INDEX IF NOT EXISTS idx_event_log_guild_event ON event_log(guild_id, event_id)")
        self.db.execute("CREATE INDEX IF NOT EXISTS idx_event_log_type_event ON event_log(event_type, event_id)")

    # ------------------------
    # QUEUE METHODS
    # ------------------------

    async def log_message(self, guild_id, user_id, channel_id):
        now = datetime.datetime.utcnow()
        self.message_buffer.append({
            "guild":     guild_id,
            "user":      user_id,
            "channel":   channel_id,
            "hour":      now.hour,
            "timestamp": now.isoformat()
        })

    async def log_status_change(self, guild_id, user_id, before, after):
        self.status_buffer.append({
            "guild":     guild_id,
            "user":      user_id,
            "before":    before,
            "after":     after,
            "timestamp": datetime.datetime.utcnow().isoformat()
        })

    async def log_game(self, guild_id, user_id, game):
        self.game_buffer.append({
            "guild": guild_id,
            "user":  user_id,
            "game":  game
        })

    def queue_event(self, event_type, args, kwargs=None):
        if str(event_type) in _SOCKET_FRAME_EVENTS:
            args = tuple(_summarize_socket_frame(value) for value in args)
        values = [_serialize_event_value(value) for value in args]
        if kwargs:
            values.append(_serialize_event_value(kwargs))
        payload = json.dumps(values, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        guild_id = None
        actor_id = None
        target_id = None
        channel_id = None
        for value in values:
            if not isinstance(value, dict):
                continue
            guild = value.get("guild")
            channel = value.get("channel")
            guild_data = guild if isinstance(guild, dict) else {}
            channel_data = channel if isinstance(channel, dict) else {}
            guild_id = guild_id or value.get("guild_id") or guild_data.get("id")
            channel_id = channel_id or value.get("channel_id") or channel_data.get("id")
            actor = value.get("author") or value.get("user") or value.get("member")
            actor_id = actor_id or value.get("user_id") or (actor.get("id") if isinstance(actor, dict) else None)
            target = value.get("target") or value.get("member") or value.get("user")
            target_id = target_id or value.get("target_id") or (target.get("id") if isinstance(target, dict) else None)
        if guild_id is None and str(event_type).startswith("guild_") and values:
            first = values[0]
            if isinstance(first, dict):
                guild_id = first.get("id")
        self.event_buffer.append({
            "guild_id": str(guild_id) if guild_id is not None else None,
            "event_type": str(event_type),
            "occurred_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "actor_id": str(actor_id) if actor_id is not None else None,
            "target_id": str(target_id) if target_id is not None else None,
            "channel_id": str(channel_id) if channel_id is not None else None,
            "payload_json": payload,
        })

    def attach_dispatch_logger(self, bot):
        """Journal every Discord event into event_log.

        discord.py reaches event dispatch through two separate references: ``bot.dispatch`` (used by
        the websocket, commands, app commands and custom events) and the one ``ConnectionState``
        captured at construction (used for most gateway events: messages, members, reactions, voice,
        roles, channels, ...). Both are wrapped; wrapping only ``bot.dispatch`` misses the second.
        ``on_error`` is called directly by discord.py rather than dispatched, so it is wrapped too.
        Set BOT_EVENT_LOG_EXCLUDE (comma-separated event names) to skip noisy events.
        """
        bot._dashboard_event_journal = self
        if getattr(bot, "_dashboard_event_dispatch_installed", False):
            return

        excluded = _excluded_event_types()

        def journal(event, args, kwargs):
            journal_db = getattr(bot, "_dashboard_event_journal", None)
            if journal_db is None or str(event) in excluded:
                return
            try:
                journal_db.queue_event(event, args, kwargs)
            except Exception:
                logger.exception("Could not serialize Discord event %s for the event journal.", event)

        def wrap_dispatch(original):
            def dispatch_with_event_log(event, *args, **kwargs):
                original(event, *args, **kwargs)
                journal(event, args, kwargs)
            return dispatch_with_event_log

        bot.dispatch = wrap_dispatch(bot.dispatch)
        state = getattr(bot, "_connection", None)
        if state is not None and callable(getattr(state, "dispatch", None)):
            state.dispatch = wrap_dispatch(state.dispatch)
        else:
            logger.warning("Could not find discord.py's connection state; gateway events will not be journaled.")

        original_on_error = bot.on_error

        async def on_error_with_event_log(event_method, /, *args, **kwargs):
            journal(
                "error",
                (event_method, *args),
                {"traceback": traceback.format_exc()},
            )
            await original_on_error(event_method, *args, **kwargs)

        bot.on_error = on_error_with_event_log
        bot._dashboard_event_dispatch_installed = True

    # ------------------------
    # FLUSH WORKER
    # ------------------------

    async def _flush_worker(self):
        while True:
            await asyncio.sleep(self.FLUSH_INTERVAL)
            await self.flush()

    async def flush(self):
        if not self.message_buffer and not self.status_buffer and not self.game_buffer and not self.event_buffer:
            return

        # Drain buffers atomically so new events can keep arriving
        messages = self.message_buffer[:]
        statuses = self.status_buffer[:]
        games    = self.game_buffer[:]
        events   = self.event_buffer[:]
        self.message_buffer.clear()
        self.status_buffer.clear()
        self.game_buffer.clear()
        self.event_buffer.clear()

        for event in messages:
            guild     = event["guild"]
            user      = event["user"]
            channel   = event["channel"]
            hour      = event["hour"]
            timestamp = event["timestamp"]

            self.db.execute("""
            INSERT INTO users (guild_id, user_id, message_count, last_active)
            VALUES (?, ?, 1, ?)
            ON CONFLICT(guild_id, user_id)
            DO UPDATE SET
                message_count = message_count + 1,
                last_active   = excluded.last_active
            """, (guild, user, timestamp))

            self.db.execute("""
            INSERT INTO channel_activity (guild_id, user_id, channel_id, count)
            VALUES (?, ?, ?, 1)
            ON CONFLICT(guild_id, user_id, channel_id)
            DO UPDATE SET count = count + 1
            """, (guild, user, channel))

            self.db.execute("""
            INSERT INTO user_hours (guild_id, user_id, hour, count)
            VALUES (?, ?, ?, 1)
            ON CONFLICT(guild_id, user_id, hour)
            DO UPDATE SET count = count + 1
            """, (guild, user, hour))

            self.db.execute("""
            INSERT INTO server_hours (guild_id, hour, count)
            VALUES (?, ?, 1)
            ON CONFLICT(guild_id, hour)
            DO UPDATE SET count = count + 1
            """, (guild, hour))

        for event in statuses:
            self.db.execute("""
            INSERT INTO status_changes (guild_id, user_id, timestamp, from_status, to_status)
            VALUES (?, ?, ?, ?, ?)
            """, (event["guild"], event["user"], event["timestamp"], event["before"], event["after"]))

        for event in games:
            self.db.execute("""
            INSERT INTO games (guild_id, user_id, game, count)
            VALUES (?, ?, ?, 1)
            ON CONFLICT(guild_id, user_id, game)
            DO UPDATE SET count = count + 1
            """, (event["guild"], event["user"], event["game"]))

        if events:
            self.db.executemany(
                """INSERT INTO event_log
                   (guild_id, event_type, occurred_at, actor_id, target_id, channel_id, payload_json)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                [
                    (
                        event["guild_id"],
                        event["event_type"],
                        event["occurred_at"],
                        event["actor_id"],
                        event["target_id"],
                        event["channel_id"],
                        event["payload_json"],
                    )
                    for event in events
                ],
            )

        # SQLHandler commits on each execute(); nothing extra needed here

    # ------------------------
    # QUERY METHODS
    # ------------------------

    def get_user(self, guild_id, user_id):
        return self.db.fetchone(
            "SELECT * FROM users WHERE guild_id=? AND user_id=?",
            (guild_id, user_id)
        )

    def get_top_users(self, guild_id, limit=10):
        return self.db.fetchall("""
        SELECT user_id, message_count
        FROM users
        WHERE guild_id=?
        ORDER BY message_count DESC
        LIMIT ?
        """, (guild_id, limit))

    def get_top_channels(self, guild_id, limit=10):
        return self.db.fetchall("""
        SELECT channel_id, SUM(count) as total
        FROM channel_activity
        WHERE guild_id=?
        GROUP BY channel_id
        ORDER BY total DESC
        LIMIT ?
        """, (guild_id, limit))

    def get_user_games(self, guild_id, user_id):
        return self.db.fetchall("""
        SELECT game, count
        FROM games
        WHERE guild_id=? AND user_id=?
        ORDER BY count DESC
        LIMIT 5
        """, (guild_id, user_id))

    def get_busiest_hour(self, guild_id):
        return self.db.fetchone("""
        SELECT hour, count
        FROM server_hours
        WHERE guild_id=?
        ORDER BY count DESC
        LIMIT 1
        """, (guild_id,))

    async def close(self):
        self.flush_task.cancel()
        try:
            await self.flush_task
        except asyncio.CancelledError:
            await self.flush()
        self.db.close()

    def cleanup_status_changes(self, days=30):
        cutoff = (datetime.datetime.utcnow() - datetime.timedelta(days=days)).isoformat()

        query = """
            DELETE FROM status_changes
            WHERE timestamp < ?
            AND rowid NOT IN (
                SELECT rowid FROM (
                    -- keep latest per user
                    SELECT rowid
                    FROM status_changes s1
                    WHERE timestamp = (
                        SELECT MAX(timestamp)
                        FROM status_changes s2
                        WHERE s2.guild_id = s1.guild_id
                        AND s2.user_id = s1.user_id
                    )

                    UNION

                    -- keep latest per transition
                    SELECT rowid
                    FROM status_changes s1
                    WHERE timestamp = (
                        SELECT MAX(timestamp)
                        FROM status_changes s2
                        WHERE s2.guild_id = s1.guild_id
                        AND s2.user_id = s1.user_id
                        AND s2.from_status = s1.from_status
                        AND s2.to_status = s1.to_status
                    )
                )
            )
        """

        return self.db.execute(query, (cutoff,), return_rowcount=True)
    def _archive_dir(self, archive_dir=None) -> Path:
        base = Path(archive_dir) if archive_dir else Path("data/archives/analytics")
        base.mkdir(parents=True, exist_ok=True)
        return base

    def _archive_rows(self, kind: str, rows: list[dict], archive_dir: Path) -> tuple[int, str | None]:
        if not rows:
            return 0, None
        path = archive_dir / archive_name(kind)
        count = write_jsonl_zst(path, rows)
        return count, str(path)

    def archive_status_changes(self, days: int = 30, archive_dir=None) -> dict:
        """Archive status_changes older than `days` to zstd JSONL, then delete archived rows."""
        archive_dir = self._archive_dir(archive_dir)
        cutoff = (datetime.datetime.utcnow() - datetime.timedelta(days=days)).isoformat()
        rows = self.db.fetchall(
            """
            SELECT rowid AS rowid, guild_id, user_id, timestamp, from_status, to_status
            FROM status_changes
            WHERE timestamp < ?
            ORDER BY timestamp ASC
            """,
            (cutoff,),
        ) or []
        items = []
        rowids = []
        for r in rows:
            if isinstance(r, dict):
                rowids.append(r["rowid"])
                items.append(r)
            else:
                rowids.append(r[0])
                items.append({
                    "rowid": r[0], "guild_id": r[1], "user_id": r[2],
                    "timestamp": r[3], "from_status": r[4], "to_status": r[5],
                })
        archived, path = self._archive_rows("status_changes", items, archive_dir)
        deleted = 0
        if rowids:
            for i in range(0, len(rowids), 500):
                chunk = rowids[i:i + 500]
                q = f"DELETE FROM status_changes WHERE rowid IN ({','.join('?' * len(chunk))})"
                deleted += int(self.db.execute(q, tuple(chunk), return_rowcount=True) or 0)
        return {"kind": "status_changes", "archived": archived, "deleted": deleted, "file": path}

    def archive_event_log(self, days: int = 30, archive_dir=None) -> dict:
        """Archive event_log rows older than `days` to zstd JSONL, then delete archived rows."""
        archive_dir = self._archive_dir(archive_dir)
        cutoff = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days)).isoformat()
        rows = self.db.fetchall(
            """
            SELECT event_id, guild_id, event_type, occurred_at, actor_id, target_id, channel_id, payload_json
            FROM event_log
            WHERE occurred_at < ?
            ORDER BY occurred_at ASC
            """,
            (cutoff,),
        ) or []
        items = []
        ids = []
        for r in rows:
            if isinstance(r, dict):
                ids.append(r["event_id"])
                items.append(r)
            else:
                rec = {
                    "event_id": r[0], "guild_id": r[1], "event_type": r[2], "occurred_at": r[3],
                    "actor_id": r[4], "target_id": r[5], "channel_id": r[6], "payload_json": r[7],
                }
                ids.append(r[0])
                items.append(rec)
        archived, path = self._archive_rows("event_log", items, archive_dir)
        deleted = 0
        if ids:
            for i in range(0, len(ids), 500):
                chunk = ids[i:i + 500]
                q = f"DELETE FROM event_log WHERE event_id IN ({','.join('?' * len(chunk))})"
                deleted += int(self.db.execute(q, tuple(chunk), return_rowcount=True) or 0)
        return {"kind": "event_log", "archived": archived, "deleted": deleted, "file": path}

    def cleanup_old_entries(self, days: int = 30, archive_dir=None) -> int:
        """Archive old bot log data (>days) to zstd JSONL and remove it from DB.

        Returns number of rows removed from the live DB. Archived rows remain
        readable via read_archived_* helpers.
        """
        total_deleted = 0
        try:
            result = self.archive_status_changes(days=days, archive_dir=archive_dir)
            total_deleted += int(result.get("deleted") or 0)
            logger.info("Archived status_changes: %s", result)
        except Exception:
            logger.exception("Failed to archive status_changes")
        try:
            result = self.archive_event_log(days=days, archive_dir=archive_dir)
            total_deleted += int(result.get("deleted") or 0)
            logger.info("Archived event_log: %s", result)
        except Exception:
            logger.exception("Failed to archive event_log")
        return total_deleted

    def read_archived_status_changes(self, archive_dir=None, guild_id=None, user_id=None,
                                     since: str | None = None, until: str | None = None, limit: int | None = None):
        """Read archived status_changes rows from zstd JSONL archives."""
        archive_dir = self._archive_dir(archive_dir)
        out = []
        for path in iter_archives(archive_dir, prefix="status_changes-"):
            for row in iter_jsonl_zst(path):
                ts = row.get("timestamp")
                if guild_id is not None and str(row.get("guild_id")) != str(guild_id):
                    continue
                if user_id is not None and str(row.get("user_id")) != str(user_id):
                    continue
                if since and (not ts or ts < since):
                    continue
                if until and (not ts or ts > until):
                    continue
                out.append(row)
                if limit is not None and len(out) >= limit:
                    return out
        return out

    def read_archived_event_log(self, archive_dir=None, guild_id=None, event_type=None,
                                since: str | None = None, until: str | None = None, limit: int | None = None):
        """Read archived event_log rows from zstd JSONL archives."""
        archive_dir = self._archive_dir(archive_dir)
        out = []
        for path in iter_archives(archive_dir, prefix="event_log-"):
            for row in iter_jsonl_zst(path):
                ts = row.get("occurred_at")
                if guild_id is not None and str(row.get("guild_id")) != str(guild_id):
                    continue
                if event_type is not None and str(row.get("event_type")) != str(event_type):
                    continue
                if since and (not ts or ts < since):
                    continue
                if until and (not ts or ts > until):
                    continue
                out.append(row)
                if limit is not None and len(out) >= limit:
                    return out
        return out
    def get_status_changes(self, guild_id=None, user_id=None, since: str | None = None,
                           until: str | None = None, limit: int | None = None, include_archived: bool = True):
        """Read status changes from live DB and (optionally) zstd archives."""
        where = []
        params = []
        if guild_id is not None:
            where.append("guild_id=?")
            params.append(str(guild_id))
        if user_id is not None:
            where.append("user_id=?")
            params.append(str(user_id))
        if since:
            where.append("timestamp>=?")
            params.append(since)
        if until:
            where.append("timestamp<=?")
            params.append(until)
        sql = "SELECT guild_id, user_id, timestamp, from_status, to_status FROM status_changes"
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY timestamp ASC"
        if limit is not None:
            sql += " LIMIT ?"
            params.append(int(limit))
        rows = self.db.fetchall(sql, tuple(params)) or []
        out = []
        for r in rows:
            if isinstance(r, dict):
                out.append(r)
            else:
                out.append({"guild_id": r[0], "user_id": r[1], "timestamp": r[2], "from_status": r[3], "to_status": r[4]})
        if include_archived:
            remaining = None if limit is None else max(0, int(limit) - len(out))
            if remaining != 0:
                archived = self.read_archived_status_changes(
                    guild_id=guild_id, user_id=user_id, since=since, until=until, limit=remaining)
                out = archived + out
                out.sort(key=lambda x: x.get("timestamp") or "")
                if limit is not None:
                    out = out[:int(limit)]
        return out

    def get_event_log(self, guild_id=None, event_type=None, since: str | None = None,
                      until: str | None = None, limit: int | None = None, include_archived: bool = True):
        """Read event log rows from live DB and (optionally) zstd archives."""
        where = []
        params = []
        if guild_id is not None:
            where.append("guild_id=?")
            params.append(str(guild_id))
        if event_type is not None:
            where.append("event_type=?")
            params.append(str(event_type))
        if since:
            where.append("occurred_at>=?")
            params.append(since)
        if until:
            where.append("occurred_at<=?")
            params.append(until)
        sql = "SELECT event_id, guild_id, event_type, occurred_at, actor_id, target_id, channel_id, payload_json FROM event_log"
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY occurred_at ASC"
        if limit is not None:
            sql += " LIMIT ?"
            params.append(int(limit))
        rows = self.db.fetchall(sql, tuple(params)) or []
        out = []
        for r in rows:
            if isinstance(r, dict):
                out.append(r)
            else:
                out.append({
                    "event_id": r[0], "guild_id": r[1], "event_type": r[2], "occurred_at": r[3],
                    "actor_id": r[4], "target_id": r[5], "channel_id": r[6], "payload_json": r[7],
                })
        if include_archived:
            remaining = None if limit is None else max(0, int(limit) - len(out))
            if remaining != 0:
                archived = self.read_archived_event_log(
                    guild_id=guild_id, event_type=event_type, since=since, until=until, limit=remaining)
                out = archived + out
                out.sort(key=lambda x: x.get("occurred_at") or "")
                if limit is not None:
                    out = out[:int(limit)]
        return out

