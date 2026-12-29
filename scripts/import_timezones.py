"""Import timezone sheet into Botkisser DB.

Usage:
  python scripts/import_timezones.py [path/to/den_timezones.xlsx|.csv|.numbers]

If a user already has a timezone in the DB, the existing entry is kept.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from utils.db_handlers.timezones_db import TimezonesDB
from utils.den_debrief.den_tz import _rows, _uid, parse_zone, describe

DEFAULTS = [
    ROOT / "data" / "den_timezones.xlsx",
    ROOT / "data" / "den_timezones.csv",
    ROOT / "utils" / "den_debrief" / "den_timezones.xlsx",
    ROOT / "utils" / "den_debrief" / "den_timezones.csv",
]

def find_sheet(arg=None):
    if arg:
        p = Path(arg)
        if p.exists():
            return p
        raise SystemExit(f"Not found: {p}")
    for p in DEFAULTS:
        if p.exists():
            return p
    raise SystemExit("No timezone sheet found. Pass a path to .xlsx/.csv/.numbers")

def main():
    sheet = find_sheet(sys.argv[1] if len(sys.argv) > 1 else None)
    rows = _rows(sheet)
    head = [str(c or "").strip().lower() for c in rows[0]]
    def col(prefix):
        return next((i for i, h in enumerate(head) if h.startswith(prefix)), None)
    c_id, c_name, c_inf, c_conf = col("user id"), col("name"), col("inferred"), col("confidence")
    c_ovr, c_evi = col("override"), col("evidence")
    if c_id is None:
        raise SystemExit(f"{sheet}: no 'User ID' column")

    db = TimezonesDB()
    imported = 0
    skipped = 0
    bad = 0
    for r in rows[1:]:
        def cell(i):
            return r[i] if i is not None and i < len(r) else None
        uid = _uid(cell(c_id))
        if uid is None:
            continue
        tz_text = None
        source = None
        conf = None
        # same priority as TzResolver
        for src, i in (("override", c_ovr), ("evidence", c_evi)):
            val = cell(i)
            if val is None or not str(val).strip() or str(val).strip().lower() == "none":
                continue
            if parse_zone(str(val)):
                tz_text = str(val).strip()
                source = src
                break
        if tz_text is None:
            val = cell(c_inf)
            conf = str(cell(c_conf) or "").strip().lower() or None
            if val is not None and str(val).strip() and parse_zone(str(val)):
                tz_text = str(val).strip()
                source = "inferred"
        if tz_text is None:
            continue
        existing = db.get_timezone(uid)
        if existing:
            skipped += 1
            continue
        db.set_timezone(uid, tz_text, source=source, confidence=conf, overwrite=False)
        imported += 1
    print(f"Sheet: {sheet}")
    print(f"Imported: {imported}  Existing kept: {skipped}  Bad/unusable: {bad}")

if __name__ == "__main__":
    main()
