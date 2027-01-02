"""Backs up what only lives in the Upstash store: the wiki, forms and applications.

Sign-in sessions are deliberately left out, since they hold Discord tokens.
"""
import datetime
import gzip
import json
from pathlib import Path

PATTERNS = ("wiki:*", "site:forms", "site:timezone*", "lr:app*", "lr:form*")
SKIP = ("wiki:lock", "wiki:rate:")
FOLDER = Path("data/backups")
KEEP = 14
READ = {"string": "GET", "list": "LRANGE", "set": "SMEMBERS", "hash": "HGETALL"}


def export(cmd) -> dict:
    keys = set()
    for pattern in PATTERNS:
        cursor = "0"
        while True:
            cursor, batch = cmd("SCAN", cursor, "MATCH", pattern, "COUNT", 500)
            keys.update(batch)
            if str(cursor) == "0":
                break
    out = {}
    for key in sorted(k for k in keys if not k.startswith(SKIP)):
        kind = cmd("TYPE", key)
        if kind in READ:
            out[key] = {"type": kind, "value": cmd("LRANGE", key, 0, -1) if kind == "list" else cmd(READ[kind], key)}
    return out


def write(cmd, folder: Path = FOLDER, keep: int = KEEP) -> Path | None:
    data = export(cmd)
    if not data:  # never replace good backups with empty ones
        return None
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"store-{datetime.date.today().isoformat()}.json.gz"
    tmp = path.with_suffix(".tmp")
    with gzip.open(tmp, "wt", encoding="utf-8") as handle:
        json.dump(data, handle)
    tmp.chmod(0o600)
    tmp.replace(path)
    for old in sorted(folder.glob("store-*.json.gz"))[:-keep]:
        old.unlink()
    return path


def restore(cmd, data: dict, prefix: str = "") -> int:
    """Puts backed-up keys back, replacing what's there now. Other keys are left alone."""
    count = 0
    for key, item in data.items():
        if not key.startswith(prefix):
            continue
        kind, value = item["type"], item["value"]
        cmd("DEL", key)
        if kind == "string":
            cmd("SET", key, value)
        elif value:
            cmd({"list": "RPUSH", "set": "SADD", "hash": "HSET"}[kind], key, *value)
        count += 1
    return count
