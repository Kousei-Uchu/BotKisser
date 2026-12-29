"""Per-person timezones for Den Debrief.

Each member gets the first of these that exists:
  1. OVERRIDE   the hand-filled column in the timezone sheet (always wins)
  2. evidence   an optional "Evidence" column (e.g. filled in from the den_locscan results)
  3. inferred   the whole-hour UTC offset guessed from when they are quiet ("UTC-5")
  4. default    the server timezone (--tz)

The sheet can be .csv, .xlsx or .numbers (the last needs `pip install numbers-parser`).
Columns are found by header name, so extra or reordered columns don't matter:
  "User ID", "Inferred", "Confidence", "OVERRIDE ...", and optionally "Evidence".

Values can be an IANA name (Europe/Berlin), a fixed offset (UTC+1, GMT-3:30), a common
abbreviation (CET, EST), or free text that contains one of those ("America/Edmonton or
America/Regina" resolves to the first). Anything that can't be read is reported, not guessed.
"""
import csv
import re
from datetime import timedelta, timezone, tzinfo
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

# Abbreviations map to a region that follows the same daylight-saving rules.
ABBREV = {
    "CET": "Europe/Berlin", "CEST": "Europe/Berlin", "EET": "Europe/Helsinki", "EEST": "Europe/Helsinki",
    "WET": "Europe/Lisbon", "BST": "Europe/London", "GMT": "UTC", "UTC": "UTC",
    "EST": "America/New_York", "EDT": "America/New_York", "CST": "America/Chicago", "CDT": "America/Chicago",
    "MST": "America/Denver", "MDT": "America/Denver", "PST": "America/Los_Angeles", "PDT": "America/Los_Angeles",
    "AEST": "Australia/Sydney", "AEDT": "Australia/Sydney", "NZST": "Pacific/Auckland", "NZDT": "Pacific/Auckland",
}
CONFIDENCE_RANK = {"low": 1, "medium": 2, "high": 3}
_OFFSET = re.compile(r"(?:UTC|GMT)\s*([+\-−])\s*(\d{1,2})(?::?(\d{2}))?", re.I)
_IANA = re.compile(r"[A-Za-z]+(?:/[A-Za-z0-9_+\-]+)+")


def _offset_zone(sign, hh, mm):
    mins = int(hh) * 60 + int(mm or 0)
    if sign != "+":
        mins = -mins
    if abs(mins) > 14 * 60:
        return None
    return timezone(timedelta(minutes=mins))


def parse_zone(text):
    """Turn sheet text into a tzinfo, or None if there is nothing usable in it."""
    s = (text or "").strip()
    if not s or s.lower() in ("none", "unknown", "nan"):
        return None
    for tok in _IANA.findall(s):  # real zone names win over anything else in the text
        try:
            return ZoneInfo(tok)
        except (ZoneInfoNotFoundError, ValueError):
            continue
    m = _OFFSET.search(s)
    if m:
        return _offset_zone(m.group(1).replace("−", "-"), m.group(2), m.group(3))
    for word in re.findall(r"[A-Za-z]+", s):
        if word.upper() in ABBREV:
            return ZoneInfo(ABBREV[word.upper()])
    return None


def _rows(path):
    path = Path(path)
    ext = path.suffix.lower()
    if ext == ".csv":
        with open(path, newline="", encoding="utf-8-sig") as f:
            return [list(r) for r in csv.reader(f)]
    if ext in (".xlsx", ".xlsm"):
        import openpyxl
        ws = openpyxl.load_workbook(path, read_only=True, data_only=True).worksheets[0]
        return [list(r) for r in ws.iter_rows(values_only=True)]
    if ext == ".numbers":
        from numbers_parser import Document
        return [list(r) for r in Document(str(path)).sheets[0].tables[0].rows(values_only=True)]
    raise ValueError(f"Unsupported timezone sheet type: {path.name} (use .csv, .xlsx or .numbers)")


def _uid(v):
    if v is None:
        return None
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    s = str(v).strip()
    return int(s) if s.isdigit() else None


def describe(z):
    key = getattr(z, "key", None)
    if key:
        return key, None
    off = z.utcoffset(None)
    return None, int(off.total_seconds() // 60) if off is not None else 0


class TzResolver:
    """resolver.for_user(user_id) -> tzinfo. Falls back to `default` for anyone not in the sheet."""

    def __init__(self, default, sheet=None, min_confidence="low", db_path=None):
        self.default = default
        self.by_user = {}   # id -> (tzinfo, source)
        self.problems = []  # (id, name, text) for sheet cells that couldn't be read
        # DB first (preferred source when present)
        if db_path:
            try:
                self._load_db(db_path)
            except Exception as e:
                self.problems.append((None, None, f"could not load timezone db {db_path}: {e}"))
        if sheet:
            try:
                self._load(sheet, CONFIDENCE_RANK.get(str(min_confidence).lower(), 1))
            except Exception as e:
                self.problems.append((None, None, f"could not load timezone sheet {sheet}: {e}"))

    def _load_db(self, db_path):
        import sqlite3
        con = sqlite3.connect(db_path)
        con.row_factory = sqlite3.Row
        try:
            rows = con.execute("SELECT user_id, timezone, source, confidence FROM user_timezones").fetchall()
        except Exception:
            con.close()
            return
        con.close()
        for r in rows:
            uid = int(r["user_id"])
            if uid in self.by_user:
                continue
            z = parse_zone(str(r["timezone"] or ""))
            if z:
                self.by_user[uid] = (z, r["source"] or "db")

    def _load(self, sheet, min_rank):
        rows = _rows(sheet)
        head = [str(c or "").strip().lower() for c in rows[0]]

        def col(prefix):
            return next((i for i, h in enumerate(head) if h.startswith(prefix)), None)

        c_id, c_name, c_inf, c_conf = col("user id"), col("name"), col("inferred"), col("confidence")
        c_ovr, c_evi = col("override"), col("evidence")
        if c_id is None:
            raise ValueError(f"{sheet}: no 'User ID' column")

        def cell(r, i):
            return r[i] if i is not None and i < len(r) else None

        for r in rows[1:]:
            uid = _uid(cell(r, c_id))
            if uid is None:
                continue
            if uid in self.by_user:
                continue  # DB entry already exists; prefer it
            name = cell(r, c_name)
            for src, i in (("override", c_ovr), ("evidence", c_evi)):
                text = cell(r, i)
                if text is None or not str(text).strip() or str(text).strip().lower() == "none":
                    continue
                z = parse_zone(str(text))
                if z:
                    self.by_user[uid] = (z, src)
                    break
                self.problems.append((uid, name, str(text)))
            else:
                rank = CONFIDENCE_RANK.get(str(cell(r, c_conf) or "").strip().lower(), 0)
                z = parse_zone(str(cell(r, c_inf) or "")) if rank >= min_rank else None
                if z:
                    self.by_user[uid] = (z, "inferred")

    def for_user(self, uid) -> tzinfo:
        hit = self.by_user.get(uid)
        return hit[0] if hit else self.default

    def source(self, uid):
        hit = self.by_user.get(uid)
        return hit[1] if hit else "default"

    def spec(self, uid):
        """How a web page can rebuild this person's clock: (IANA name or None, fixed offset in minutes or None)."""
        return describe(self.for_user(uid))

    def summary(self):
        counts = {}
        for _, src in self.by_user.values():
            counts[src] = counts.get(src, 0) + 1
        return counts
