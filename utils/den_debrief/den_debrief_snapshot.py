
from __future__ import annotations

import os
import shutil
import sqlite3
import tempfile
from collections import defaultdict
from datetime import datetime
from pathlib import Path


MAX_GAP_HOURS = 24

# Raspberry Pi database location (legacy hardcoded path)
PI_DATABASE = Path(
    "/home/kousei/code/The-Den-Bot/data/analytics.db"
)

# Already-formatted database extracted from the ZIP
LOCAL_DATABASE = Path(__file__).resolve().parent / "den-debrief-metrics.db"


def _local_bot_database_candidates() -> list[Path]:
    """Likely analytics DB locations when running inside Botkisser on the Pi."""
    here = Path(__file__).resolve()
    bot_root = here.parent.parent.parent  # utils/den_debrief/ -> utils/ -> bot root
    return [
        Path(os.environ.get("DEN_ANALYTICS_DB", "")).expanduser()
        if os.environ.get("DEN_ANALYTICS_DB") else None,
        bot_root / "data" / "analytics.db",
        Path.cwd() / "data" / "analytics.db",
        PI_DATABASE,
    ]


def _usable_database(path: Path) -> bool:
    """Check that a database exists and is readable without modifying it."""
    if not path.is_file():
        return False

    try:
        db = sqlite3.connect(
            f"file:{path.resolve()}?mode=ro", uri=True, timeout=5
        )
        try:
            check = db.execute("PRAGMA quick_check").fetchone()
            tables = {
                row[0] for row in db.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
            return check[0] == "ok" and "status_changes" in tables
        finally:
            db.close()
    except (sqlite3.Error, OSError):
        return False


def _database_file_present(path: Path) -> bool:
    """Cheap check for network candidates (SQLite can't open a live WAL database in place over SMB)."""
    try:
        return path.is_file() and path.stat().st_size > 0
    except OSError:
        return False


def _stage_network_copy(source: Path, work_dir: Path, attempts: int = 4) -> Path:
    """Copy a live WAL-mode database off a network share and return a standalone local copy.

    The main file and its -wal are copied locally, then the WAL is folded in. The bot keeps
    writing, so retry if the main file changed mid-copy (a checkpoint) or the copy fails checks.
    """
    local = work_dir / "network-copy.db"
    local_wal = Path(str(local) + "-wal")
    local_shm = Path(str(local) + "-shm")
    wal = Path(str(source) + "-wal")
    last_error = "unknown"

    for _ in range(attempts):
        for part in (local, local_wal, local_shm):
            part.unlink(missing_ok=True)

        before = source.stat()
        shutil.copyfile(source, local)
        if wal.is_file():
            shutil.copyfile(wal, local_wal)
        after = source.stat()

        if (before.st_mtime_ns, before.st_size) != (after.st_mtime_ns, after.st_size):
            last_error = "database was checkpointed while copying"
            continue

        try:
            db = sqlite3.connect(local, timeout=30)
            try:
                db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                db.execute("PRAGMA journal_mode=DELETE")
                check = db.execute("PRAGMA quick_check").fetchone()
                tables = {
                    row[0] for row in db.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    )
                }
            finally:
                db.close()
        except sqlite3.Error as e:
            last_error = f"copy would not open ({e})"
            continue

        if check[0] != "ok":
            last_error = f"integrity check said {check[0]!r}"
        elif "status_changes" not in tables:
            last_error = "no status_changes table"
        else:
            local_wal.unlink(missing_ok=True)
            local_shm.unlink(missing_ok=True)
            return local

    raise RuntimeError(f"could not get a consistent copy from the network drive: {last_error}")


def _find_network_database() -> Path | None:
    """Find the Pi database on a mounted network drive."""

    # Explicit path takes priority if configured.
    configured = os.environ.get("DEN_DEBRIEF_NETWORK_DATABASE")
    if configured:
        candidate = Path(configured).expanduser()
        if _database_file_present(candidate):
            return candidate

    # Search common macOS network-drive mount locations.
    volumes = Path("/Volumes")

    if volumes.exists():
        for volume in volumes.iterdir():
            candidates = [
                volume / "code/The-Den-Bot/data/analytics.db",
                volume / "The-Den-Bot/data/analytics.db",
                volume / "kousei/code/The-Den-Bot/data/analytics.db",
            ]

            for candidate in candidates:
                if _database_file_present(candidate):
                    return candidate

    return None


def _make_snapshot(source_path: Path, snapshot_path: Path) -> None:
    """Make a consistent SQLite snapshot, including committed WAL content."""

    source = sqlite3.connect(
        f"file:{source_path.resolve()}?mode=ro",
        uri=True,
        timeout=30,
    )
    destination = sqlite3.connect(snapshot_path)

    try:
        source.backup(destination, pages=256, sleep=0.1)
    finally:
        destination.close()
        source.close()


def _compile_database(snapshot_path: Path, output_path: Path) -> None:
    """Convert the raw snapshot into the Den Debrief database format."""

    source = sqlite3.connect(
        f"file:{snapshot_path.resolve()}?mode=ro", uri=True
    )
    db = sqlite3.connect(output_path)

    try:
        source.backup(db)
    finally:
        source.close()

    try:
        db.execute("PRAGMA journal_mode=DELETE")
        db.execute("PRAGMA synchronous=NORMAL")

        db.executescript("""
        CREATE TABLE den_debrief_metadata (
            key TEXT PRIMARY KEY, value TEXT
        );

        CREATE TABLE presence_intervals (
            id INTEGER PRIMARY KEY,
            guild_id TEXT, user_id TEXT,
            start_time TEXT, end_time TEXT,
            status TEXT, duration_hours REAL, gap_hours REAL,
            chain_consistent INTEGER, included INTEGER,
            exclusion_reason TEXT
        );

        CREATE TABLE presence_segments (
            id INTEGER PRIMARY KEY,
            user_id TEXT, month TEXT, status TEXT,
            start_time TEXT, end_time TEXT,
            duration_hours REAL
        );

        CREATE TABLE presence_by_user (
            user_id TEXT PRIMARY KEY,
            online_hours REAL DEFAULT 0,
            idle_hours REAL DEFAULT 0,
            dnd_hours REAL DEFAULT 0,
            offline_hours REAL DEFAULT 0,
            total_recorded_hours REAL DEFAULT 0,
            non_offline_hours REAL DEFAULT 0,
            accepted_intervals INTEGER DEFAULT 0
        );

        CREATE TABLE presence_by_month (
            month TEXT PRIMARY KEY,
            online_hours REAL DEFAULT 0,
            idle_hours REAL DEFAULT 0,
            dnd_hours REAL DEFAULT 0,
            offline_hours REAL DEFAULT 0,
            total_recorded_hours REAL DEFAULT 0,
            non_offline_hours REAL DEFAULT 0
        );

        CREATE TABLE presence_by_user_month (
            user_id TEXT, month TEXT,
            online_hours REAL DEFAULT 0,
            idle_hours REAL DEFAULT 0,
            dnd_hours REAL DEFAULT 0,
            offline_hours REAL DEFAULT 0,
            non_offline_hours REAL DEFAULT 0,
            PRIMARY KEY (user_id, month)
        );

        CREATE TABLE status_transition_summary (
            from_status TEXT, to_status TEXT,
            transition_count INTEGER,
            PRIMARY KEY (from_status, to_status)
        );

        CREATE TABLE status_transitions_by_user (
            user_id TEXT, from_status TEXT, to_status TEXT,
            transition_count INTEGER,
            PRIMARY KEY (user_id, from_status, to_status)
        );

        CREATE TABLE games_summary (
            normalized_game TEXT PRIMARY KEY,
            display_name TEXT,
            detection_count INTEGER,
            distinct_users INTEGER
        );

        CREATE TABLE games_by_user (
            user_id TEXT, normalized_game TEXT,
            display_name TEXT, detection_count INTEGER,
            PRIMARY KEY (user_id, normalized_game)
        );
        """)

        db.executemany(
            "INSERT INTO den_debrief_metadata VALUES (?, ?)",
            [
                ("source_snapshot", str(snapshot_path)),
                ("maximum_gap_hours", str(MAX_GAP_HOURS)),
                (
                    "interval_rule",
                    "Positive intervals up to 24 hours with "
                    "consistent transition chains only.",
                ),
                ("timezone", "UTC"),
            ],
        )

        # Process status events in chronological order.
        cursor = db.execute("""
            SELECT guild_id, user_id, timestamp,
                   from_status, to_status, rowid
            FROM status_changes
            ORDER BY guild_id, user_id, timestamp, rowid
        """)

        interval_buffer = []
        segment_buffer = []

        user_totals = defaultdict(lambda: defaultdict(float))
        month_totals = defaultdict(lambda: defaultdict(float))
        user_month_totals = defaultdict(lambda: defaultdict(float))
        user_interval_counts = defaultdict(int)

        previous = None

        def next_month(dt):
            if dt.month == 12:
                return datetime(dt.year + 1, 1, 1)
            return datetime(dt.year, dt.month + 1, 1)

        def flush():
            if interval_buffer:
                db.executemany("""
                    INSERT INTO presence_intervals (
                        guild_id, user_id, start_time, end_time,
                        status, duration_hours, gap_hours,
                        chain_consistent, included, exclusion_reason
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, interval_buffer)
                interval_buffer.clear()

            if segment_buffer:
                db.executemany("""
                    INSERT INTO presence_segments (
                        user_id, month, status, start_time,
                        end_time, duration_hours
                    ) VALUES (?, ?, ?, ?, ?, ?)
                """, segment_buffer)
                segment_buffer.clear()

        for guild_id, user_id, timestamp, from_status, to_status, _ in cursor:

            current = {
                "guild": guild_id,
                "user": user_id,
                "time": timestamp,
                "from": from_status,
                "to": to_status,
            }

            if previous is None or (
                previous["guild"] != guild_id
                or previous["user"] != user_id
            ):
                previous = current
                continue

            try:
                start = datetime.fromisoformat(previous["time"])
                end = datetime.fromisoformat(timestamp)
                hours = (end - start).total_seconds() / 3600
            except (ValueError, TypeError):
                previous = current
                continue

            if hours <= 0:
                previous = current
                continue

            consistent = previous["to"] == from_status
            within_limit = hours <= MAX_GAP_HOURS
            included = consistent and within_limit

            if not consistent:
                reason = "transition_mismatch"
            elif not within_limit:
                reason = "gap_over_24_hours"
            else:
                reason = None

            interval_buffer.append((
                guild_id, user_id,
                previous["time"], timestamp,
                previous["to"], hours, hours,
                int(consistent), int(included), reason,
            ))

            if included:
                status = previous["to"]
                user_interval_counts[user_id] += 1
                user_totals[user_id][status] += hours

                # Split intervals at month boundaries.
                position = start

                while position < end:
                    boundary = next_month(position)
                    segment_end = min(end, boundary)
                    segment_hours = (
                        segment_end - position
                    ).total_seconds() / 3600

                    month = position.strftime("%Y-%m")

                    segment_buffer.append((
                        user_id, month, status,
                        position.isoformat(),
                        segment_end.isoformat(),
                        segment_hours,
                    ))

                    month_totals[month][status] += segment_hours
                    user_month_totals[(user_id, month)][status] += segment_hours

                    position = segment_end

            if len(interval_buffer) >= 5000 or len(segment_buffer) >= 5000:
                flush()

            previous = current

        flush()

        # Per-user aggregates.
        for user_id, values in user_totals.items():
            online = values["online"]
            idle = values["idle"]
            dnd = values["dnd"]
            offline = values["offline"]

            db.execute("""
                INSERT INTO presence_by_user VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                user_id, online, idle, dnd, offline,
                online + idle + dnd + offline,
                online + idle + dnd,
                user_interval_counts[user_id],
            ))

        # Monthly aggregates.
        for month, values in month_totals.items():
            online = values["online"]
            idle = values["idle"]
            dnd = values["dnd"]
            offline = values["offline"]

            db.execute("""
                INSERT INTO presence_by_month VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                month, online, idle, dnd, offline,
                online + idle + dnd + offline,
                online + idle + dnd,
            ))

        # Per-user monthly aggregates.
        for (user_id, month), values in user_month_totals.items():
            db.execute("""
                INSERT INTO presence_by_user_month VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                user_id, month,
                values["online"], values["idle"],
                values["dnd"], values["offline"],
                values["online"] + values["idle"] + values["dnd"],
            ))

        # Transition summaries.
        db.execute("""
            INSERT INTO status_transition_summary
            SELECT from_status, to_status, COUNT(*)
            FROM status_changes
            GROUP BY from_status, to_status
        """)

        db.execute("""
            INSERT INTO status_transitions_by_user
            SELECT user_id, from_status, to_status, COUNT(*)
            FROM status_changes
            GROUP BY user_id, from_status, to_status
        """)

        # Normalised game/application summaries.
        db.execute("""
            INSERT INTO games_summary
            SELECT LOWER(TRIM(game)), MIN(TRIM(game)),
                   SUM(count), COUNT(DISTINCT user_id)
            FROM games
            GROUP BY LOWER(TRIM(game))
        """)

        db.execute("""
            INSERT INTO games_by_user
            SELECT user_id, LOWER(TRIM(game)),
                   MIN(TRIM(game)), SUM(count)
            FROM games
            GROUP BY user_id, LOWER(TRIM(game))
        """)

        db.executescript("""
            CREATE INDEX idx_presence_user
                ON presence_intervals(user_id);

            CREATE INDEX idx_presence_month
                ON presence_segments(month);

            CREATE INDEX idx_presence_segment_user
                ON presence_segments(user_id);

            CREATE INDEX idx_user_month_month
                ON presence_by_user_month(month);

            CREATE INDEX idx_games_user
                ON games_by_user(user_id);
        """)

        db.commit()

        check = db.execute("PRAGMA integrity_check").fetchone()
        if not check or check[0] != "ok":
            raise sqlite3.DatabaseError(
                f"Integrity check failed: {check}"
            )

    except Exception:
        db.close()
        output_path.unlink(missing_ok=True)
        raise

    db.close()


def create_analytics_snapshot() -> Path:
    """
    Create a formatted analytics DB and return its path.

    Source priority:
    1. Pi-local analytics.db
    2. Mounted network-drive analytics.db
    3. Already-formatted local den-debrief-metrics.db

    The raw temporary snapshot is deleted after compilation.
    The returned formatted DB must eventually be passed to
    cleanup_analytics_snapshot().
    """

    # 1. Local/Pi database (Botkisser data dir, env override, or legacy Pi path).
    source = None
    label = "Pi-local database"
    for candidate in _local_bot_database_candidates():
        if candidate and _usable_database(candidate):
            source = candidate
            label = "local bot database"
            break

    # 2. Network-drive database.
    if source is None:
        source = _find_network_database()
        label = "NETWORK DRIVE"

    # 3. Existing formatted local database.
    if source is None:
        if _usable_database(LOCAL_DATABASE):
            print("WARNING: Pi and network drive not reachable. Using the LOCAL "
                  f"formatted copy, which may be stale: {LOCAL_DATABASE} "
                  f"(last modified {datetime.fromtimestamp(LOCAL_DATABASE.stat().st_mtime):%Y-%m-%d %H:%M})")
            return LOCAL_DATABASE

        raise FileNotFoundError(
            "No usable analytics database found. Checked the Pi, "
            "network drive, and local formatted database."
        )

    print(f"Analytics source: {label} ({source})")

    # Create a temporary working directory.
    work_dir = Path(tempfile.mkdtemp(prefix="den-debrief-"))

    raw_snapshot = work_dir / "analytics-snapshot.db"
    formatted_db = work_dir / "den-debrief-metrics.db"

    try:
        if label == "NETWORK DRIVE":
            try:
                source = _stage_network_copy(source, work_dir)
            except Exception as e:
                shutil.rmtree(work_dir, ignore_errors=True)
                if _usable_database(LOCAL_DATABASE):
                    print(
                        f"WARNING: network drive found but could not be read ({e}). Using the LOCAL "
                        f"formatted copy, which may be stale: {LOCAL_DATABASE} "
                        f"(last modified {datetime.fromtimestamp(LOCAL_DATABASE.stat().st_mtime):%Y-%m-%d %H:%M})"
                    )
                    return LOCAL_DATABASE
                raise
        _make_snapshot(source, raw_snapshot)
        _compile_database(raw_snapshot, formatted_db)

    except Exception:
        shutil.rmtree(work_dir, ignore_errors=True)
        raise

    finally:
        # The unformatted snapshot is no longer needed.
        raw_snapshot.unlink(missing_ok=True)

    return formatted_db


def cleanup_analytics_snapshot(database_path: Path | str) -> None:
    """
    Clean up a database returned by create_analytics_snapshot().

    Does nothing to the pre-existing local fallback database.
    """

    path = Path(database_path).resolve()

    # Never delete the permanent local formatted database.
    if path == LOCAL_DATABASE.resolve():
        return

    # Safety check: only delete our own temporary output directories.
    if (
        path.name != "den-debrief-metrics.db"
        or not path.parent.name.startswith("den-debrief-")
    ):
        raise ValueError(
            f"Refusing to delete an unrecognised database: {path}"
        )

    shutil.rmtree(path.parent)
