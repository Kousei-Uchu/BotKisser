import asyncio
import datetime
import json
import logging
import re
from enum import Enum
from typing import Any

from utils.sql_handler import SQLHandler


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


def _serialize_event_value(value: Any, depth: int = 0) -> Any:
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, datetime.datetime):
        return value.isoformat()
    if isinstance(value, Enum):
        return value.name
    if depth >= 3:
        identifier = getattr(value, "id", None)
        return {"id": str(identifier)} if identifier is not None else str(value)
    if isinstance(value, dict):
        return {
            str(key): _serialize_event_value(item, depth + 1)
            for key, item in value.items()
            if not _SENSITIVE_EVENT_KEY.search(str(key))
        }
    if isinstance(value, (list, tuple, set)):
        return [_serialize_event_value(item, depth + 1) for item in value]

    to_dict = getattr(value, "to_dict", None)
    if callable(to_dict):
        converted = to_dict()
        if isinstance(converted, dict):
            return _serialize_event_value(converted, depth + 1)

    result = {}
    for field in _EVENT_FIELDS:
        if _SENSITIVE_EVENT_KEY.search(field):
            continue
        try:
            item = getattr(value, field)
        except AttributeError:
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
        bot._dashboard_event_journal = self
        if getattr(bot, "_dashboard_event_dispatch_installed", False):
            return

        original_dispatch = bot.dispatch

        def dispatch_with_event_log(event, *args, **kwargs):
            original_dispatch(event, *args, **kwargs)
            journal = getattr(bot, "_dashboard_event_journal", None)
            if journal is None:
                return
            try:
                journal.queue_event(event, args, kwargs)
            except Exception:
                logger.exception("Could not serialize Discord event %s for the event journal.", event)

        bot.dispatch = dispatch_with_event_log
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