"""
artfight_db.py
==============

SQLite-backed interaction layer between ``artfight.py`` (the Discord Cog)
and ``utils.sql_handler.SQLHandler``.

This mirrors the structure of ``analytics_db.py``: a single class owns its
own ``SQLHandler`` instance, creates its own tables/indexes on
initialization, and exposes plain async methods that the Cog can call
directly. It implements every placeholder method listed as ``# TODO`` in
``artfight.py``'s ``ArtFightCog``:

    save_user, delete_user, get_user, get_user_by_username, get_all_users,
    save_guid, guid_exists, delete_guid_cache,
    save_thread, get_thread, delete_thread_cache

``LinkedUser`` is imported lazily (inside methods, not at module scope) to
avoid a circular import, since ``artfight.py`` is expected to import
``ArtFightDB`` from this module.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Optional, Sequence

from utils.sql_handler import SQLHandler

if TYPE_CHECKING:
    from cogs.artfight import LinkedUser


class ArtFightDB:
    """Persistence layer for linked ArtFight accounts, GUID cache, and
    per-user forum thread cache.
    """

    def __init__(self, db_path: str = "data/artfight.db") -> None:
        self.db = SQLHandler(db_path)

        self._init_tables()
        self._init_indexes()

    # ------------------------
    # TABLES
    # ------------------------

    def _init_tables(self) -> None:
        self.db.execute("""
        CREATE TABLE IF NOT EXISTS artfight_users (
            discord_id         TEXT PRIMARY KEY,
            artfight_username  TEXT NOT NULL,
            rss_url            TEXT NOT NULL,
            paused             INTEGER NOT NULL DEFAULT 0
        )
        """)

        self.db.execute("""
        CREATE TABLE IF NOT EXISTS artfight_guids (
            discord_id TEXT,
            guid       TEXT,
            PRIMARY KEY (discord_id, guid)
        )
        """)

        self.db.execute("""
        CREATE TABLE IF NOT EXISTS artfight_threads (
            discord_id TEXT PRIMARY KEY,
            thread_id  TEXT NOT NULL
        )
        """)
        # SQLHandler.execute() already commits; no extra commit() needed

    # ------------------------
    # INDEXES
    # ------------------------

    def _init_indexes(self) -> None:
        self.db.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_artfight_users_username "
            "ON artfight_users(artfight_username)"
        )
        self.db.execute(
            "CREATE INDEX IF NOT EXISTS idx_artfight_guids_discord_id "
            "ON artfight_guids(discord_id)"
        )

    # ------------------------
    # ROW <-> LINKEDUSER HELPERS
    # ------------------------

    @staticmethod
    def _row_to_linked_user(row) -> "LinkedUser":
        from artfight import LinkedUser  # local import avoids circular import

        return LinkedUser(
            discord_id=int(row["discord_id"]),
            artfight_username=row["artfight_username"],
            rss_url=row["rss_url"],
            paused=bool(row["paused"]),
        )

    # ------------------------
    # LINKED USERS
    # ------------------------

    async def save_user(self, user: "LinkedUser") -> None:
        """Insert or update a linked user."""
        self.db.execute("""
        INSERT INTO artfight_users (discord_id, artfight_username, rss_url, paused)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(discord_id)
        DO UPDATE SET
            artfight_username = excluded.artfight_username,
            rss_url           = excluded.rss_url,
            paused            = excluded.paused
        """, (str(user.discord_id), user.artfight_username, user.rss_url, int(user.paused)))

    async def delete_user(self, discord_id: int) -> None:
        """Delete a linked user record."""
        self.db.execute(
            "DELETE FROM artfight_users WHERE discord_id=?",
            (str(discord_id),),
        )

    async def get_user(self, discord_id: int) -> Optional["LinkedUser"]:
        """Fetch a linked user by Discord ID, or ``None`` if not linked."""
        row = self.db.fetchone(
            "SELECT * FROM artfight_users WHERE discord_id=?",
            (str(discord_id),),
        )
        if row is None:
            return None
        return self._row_to_linked_user(row)

    async def get_user_by_username(self, artfight_username: str) -> Optional["LinkedUser"]:
        """Fetch a linked user by ArtFight username (case-insensitive)."""
        row = self.db.fetchone(
            "SELECT * FROM artfight_users WHERE artfight_username=? COLLATE NOCASE",
            (artfight_username,),
        )
        if row is None:
            return None
        return self._row_to_linked_user(row)

    async def get_all_users(self) -> Sequence["LinkedUser"]:
        """Return every linked user, paused or not."""
        rows = self.db.fetchall("SELECT * FROM artfight_users")
        return [self._row_to_linked_user(row) for row in rows]

    # ------------------------
    # GUID CACHE
    # ------------------------

    async def save_guid(self, discord_id: int, guid: str) -> None:
        """Record that a given attack GUID has been processed for a user."""
        self.db.execute("""
        INSERT INTO artfight_guids (discord_id, guid)
        VALUES (?, ?)
        ON CONFLICT(discord_id, guid) DO NOTHING
        """, (str(discord_id), guid))

    async def guid_exists(self, discord_id: int, guid: str) -> bool:
        """Return ``True`` if the given GUID has already been processed."""
        row = self.db.fetchone(
            "SELECT 1 FROM artfight_guids WHERE discord_id=? AND guid=?",
            (str(discord_id), guid),
        )
        return row is not None

    async def delete_guid_cache(self, discord_id: int) -> None:
        """Delete all cached GUIDs for a user (used on unlink)."""
        self.db.execute(
            "DELETE FROM artfight_guids WHERE discord_id=?",
            (str(discord_id),),
        )

    # ------------------------
    # THREAD CACHE
    # ------------------------

    async def save_thread(self, discord_id: int, thread_id: int) -> None:
        """Cache the forum thread ID associated with a linked user."""
        self.db.execute("""
        INSERT INTO artfight_threads (discord_id, thread_id)
        VALUES (?, ?)
        ON CONFLICT(discord_id)
        DO UPDATE SET thread_id = excluded.thread_id
        """, (str(discord_id), str(thread_id)))

    async def get_thread(self, discord_id: int) -> Optional[int]:
        """Return the cached forum thread ID for a user, if any."""
        row = self.db.fetchone(
            "SELECT thread_id FROM artfight_threads WHERE discord_id=?",
            (str(discord_id),),
        )
        if row is None:
            return None
        return int(row["thread_id"])

    async def delete_thread_cache(self, discord_id: int) -> None:
        """Delete the cached thread ID for a user (used on unlink)."""
        self.db.execute(
            "DELETE FROM artfight_threads WHERE discord_id=?",
            (str(discord_id),),
        )