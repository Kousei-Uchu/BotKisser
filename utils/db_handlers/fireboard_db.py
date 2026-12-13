import json
from utils.sql_handler import SQLHandler


class FireboardDB:

    def __init__(self):
        self.db = SQLHandler()
        self.create_tables()

    def create_tables(self):

        self.db.execute("""
        CREATE TABLE IF NOT EXISTS fireboard_messages (
            message_id INTEGER PRIMARY KEY,
            repost_id INTEGER,
            channel_id INTEGER,
            reaction_type TEXT,
            attachments TEXT,
            guild_id TEXT,
            author_id TEXT,
            content TEXT,
            created_at TEXT
        )
        """)

        self.db.execute("""
        CREATE TABLE IF NOT EXISTS fireboard_stats (
            message_id INTEGER,
            user_id INTEGER
        )
        """)
        columns = {
            row["name"] for row in self.db.fetchall("PRAGMA table_info(fireboard_messages)")
        }
        for column, column_type in (
            ("guild_id", "TEXT"),
            ("author_id", "TEXT"),
            ("content", "TEXT"),
            ("created_at", "TEXT"),
        ):
            if column not in columns:
                self.db.execute(f"ALTER TABLE fireboard_messages ADD COLUMN {column} {column_type}")

    def get_message(self, message_id):

        row = self.db.fetchone(
            "SELECT * FROM fireboard_messages WHERE message_id=?",
            (message_id,)
        )

        if not row:
            return None

        return {
            "message_id": row["message_id"],
            "repost_id": row["repost_id"],
            "channel_id": row["channel_id"],
            "reaction_type": row["reaction_type"],
            "attachments": json.loads(row["attachments"]) if row["attachments"] else [],
            "guild_id": row["guild_id"],
            "author_id": row["author_id"],
            "content": row["content"],
            "created_at": row["created_at"],
        }

    def get_original_from_repost(self, repost_id):

        row = self.db.fetchone(
            "SELECT message_id FROM fireboard_messages WHERE repost_id=?",
            (repost_id,)
        )

        return self.get_message(row["message_id"]) if row else None

    def save_message(
        self,
        message_id,
        repost_id,
        channel_id,
        reaction_type,
        attachments,
        guild_id=None,
        author_id=None,
        content=None,
        created_at=None,
    ):

        self.db.execute("""
        INSERT OR REPLACE INTO fireboard_messages
        (message_id, repost_id, channel_id, reaction_type, attachments, guild_id, author_id, content, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            message_id,
            repost_id,
            channel_id,
            reaction_type,
            json.dumps(attachments),
            str(guild_id) if guild_id is not None else None,
            str(author_id) if author_id is not None else None,
            content,
            created_at,
        ))

    def add_stat(self, message_id, user_id):

        self.db.execute(
            "INSERT INTO fireboard_stats (message_id, user_id) VALUES (?, ?)",
            (message_id, user_id)
        )

    def replace_stats(self, message_id, user_ids):
        self.db.execute("DELETE FROM fireboard_stats WHERE message_id=?", (message_id,))
        self.db.executemany(
            "INSERT INTO fireboard_stats (message_id, user_id) VALUES (?, ?)",
            [(message_id, user_id) for user_id in set(user_ids)],
        )

    def delete_message(self, message_id):
        self.db.execute("DELETE FROM fireboard_messages WHERE message_id=?", (message_id,))
        self.db.execute("DELETE FROM fireboard_stats WHERE message_id=?", (message_id,))

    def get_leaderboard(self, guild_id=None):
        if guild_id is not None:
            return self.db.fetchall("""
            SELECT s.user_id, COUNT(*) AS fires
            FROM fireboard_stats s
            JOIN fireboard_messages m ON m.message_id = s.message_id
            WHERE m.guild_id = ?
            GROUP BY s.user_id
            ORDER BY fires DESC
            LIMIT 100
            """, (str(guild_id),))
        return self.db.fetchall("""
        SELECT user_id, COUNT(*) AS fires
        FROM fireboard_stats
        GROUP BY user_id
        ORDER BY fires DESC
        LIMIT 10
        """)