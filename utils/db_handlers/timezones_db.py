import sqlite3
from utils.sql_handler import SQLHandler

class TimezonesDB(SQLHandler):
    def __init__(self, db_path="data/bot.db"):
        super().__init__(db_path)
        self._create_tables()

    def _create_tables(self):
        self.execute('''
            CREATE TABLE IF NOT EXISTS user_timezones (
                user_id INTEGER PRIMARY KEY,
                timezone TEXT NOT NULL,
                source TEXT,
                confidence TEXT,
                updated_at TEXT
            )
        ''')

    def set_timezone(self, user_id: int, timezone: str, source: str = "import", confidence: str = None, *, overwrite: bool = False):
        if overwrite:
            self.execute(
                '''INSERT INTO user_timezones (user_id, timezone, source, confidence, updated_at)
                   VALUES (?, ?, ?, ?, datetime('now'))
                   ON CONFLICT(user_id) DO UPDATE SET timezone=excluded.timezone, source=excluded.source, confidence=excluded.confidence, updated_at=datetime('now')''',
                (int(user_id), str(timezone).strip(), source, confidence),
            )
        else:
            self.execute(
                '''INSERT OR IGNORE INTO user_timezones (user_id, timezone, source, confidence, updated_at)
                   VALUES (?, ?, ?, ?, datetime('now'))''',
                (int(user_id), str(timezone).strip(), source, confidence),
            )

    def get_timezone(self, user_id: int):
        row = self.fetchone('SELECT timezone, source, confidence FROM user_timezones WHERE user_id = ?', (int(user_id),))
        if not row:
            return None
        return {"timezone": row["timezone"], "source": row["source"], "confidence": row["confidence"]}

    def all_timezones(self):
        rows = self.fetchall('SELECT user_id, timezone, source, confidence FROM user_timezones')
        return {int(r["user_id"]): {"timezone": r["timezone"], "source": r["source"], "confidence": r["confidence"]} for r in rows}
