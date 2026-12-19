from utils.sql_handler import SQLHandler


class ReactionRolesDB:
    """Which emoji on which message gives which role."""

    def __init__(self, db_path="data/reactionroles.db"):
        self.db = SQLHandler(db_path)
        self.db.execute("""
        CREATE TABLE IF NOT EXISTS reaction_roles (
            guild_id   TEXT NOT NULL,
            channel_id TEXT NOT NULL,
            message_id TEXT NOT NULL,
            emoji      TEXT NOT NULL,   -- match key: custom emoji id, or the unicode character
            display    TEXT NOT NULL,   -- how to show it: <:name:id> or the character
            role_id    TEXT NOT NULL,
            PRIMARY KEY (message_id, emoji)
        )
        """)

    def set(self, guild_id, channel_id, message_id, emoji, display, role_id):
        self.db.execute("""
        INSERT INTO reaction_roles (guild_id, channel_id, message_id, emoji, display, role_id)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(message_id, emoji)
        DO UPDATE SET guild_id = excluded.guild_id, channel_id = excluded.channel_id,
                      display = excluded.display, role_id = excluded.role_id
        """, (str(guild_id), str(channel_id), str(message_id), emoji, display, str(role_id)))

    def get(self, message_id, emoji):
        return self.db.fetchone(
            "SELECT * FROM reaction_roles WHERE message_id=? AND emoji=?",
            (str(message_id), emoji),
        )

    def remove(self, message_id, emoji) -> bool:
        return bool(self.db.execute(
            "DELETE FROM reaction_roles WHERE message_id=? AND emoji=?",
            (str(message_id), emoji), return_rowcount=True,
        ))

    def remove_message(self, message_id):
        self.db.execute("DELETE FROM reaction_roles WHERE message_id=?", (str(message_id),))

    def remove_role(self, role_id):
        self.db.execute("DELETE FROM reaction_roles WHERE role_id=?", (str(role_id),))

    def for_guild(self, guild_id):
        return self.db.fetchall(
            "SELECT * FROM reaction_roles WHERE guild_id=? ORDER BY message_id, rowid",
            (str(guild_id),),
        )

    def list_all(self):
        return self.db.fetchall("SELECT * FROM reaction_roles ORDER BY guild_id, message_id, rowid")

    def message_ids(self) -> set:
        return {int(row["message_id"]) for row in self.db.fetchall("SELECT DISTINCT message_id FROM reaction_roles")}
