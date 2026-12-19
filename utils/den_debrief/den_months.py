#!/usr/bin/env python3
"""One JSON file per month from den_debrief.db, for working out what each month was about.

Run from the den-debrief source folder:  python3 den_months.py
Reads the database only (nothing is fetched from Discord) and writes months/YYYY-MM.json and months.zip."""
import argparse, json, math, shutil, sqlite3
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from den_words import boring

ap = argparse.ArgumentParser()
ap.add_argument("--db", default="den_debrief.db")
ap.add_argument("--year", type=int, default=2026)
ap.add_argument("--tz", default="Australia/Sydney")
ap.add_argument("--out", default="months")
args = ap.parse_args()

if not Path(args.db).exists():
    raise SystemExit(f"No database at {args.db}")
db = sqlite3.connect(f"file:{Path(args.db).resolve()}?mode=ro", uri=True)
tz = ZoneInfo(args.tz)
channels = dict(db.execute("SELECT id, name FROM channels"))

# messages per month, day and channel
total, days, chans = Counter(), defaultdict(Counter), defaultdict(Counter)
for ts, cid in db.execute("SELECT ts, channel_id FROM messages"):
    d = datetime.fromtimestamp(ts, tz)
    if d.year == args.year:
        total[d.month] += 1
        days[d.month][d.date().isoformat()] += 1
        chans[d.month][channels.get(cid, "?")] += 1

# words: hwords is keyed by UTC hour ("2026-03-05T14")
words, users, by_day, year_words, cache = defaultdict(Counter), defaultdict(set), defaultdict(Counter), Counter(), {}
for hour, uid, w, n in db.execute("SELECT day, user_id, word, n FROM hwords"):
    if hour not in cache:
        cache[hour] = datetime.strptime(hour, "%Y-%m-%dT%H").replace(tzinfo=timezone.utc).astimezone(tz)
    d = cache[hour]
    if d.year != args.year or boring(w):
        continue
    words[d.month][w] += n
    users[d.month, w].add(uid)
    by_day[d.date().isoformat()][w] += n
    year_words[w] += n
if not year_words:
    raise SystemExit("No words found for that year. Run a normal crawl first.")
all_words = sum(year_words.values())


def standout(counts, floor):
    """Words used far more in this period than across the year."""
    size = sum(counts.values())
    scored = []
    for w, n in counts.items():
        lift = (n / size) / (year_words[w] / all_words)
        if n >= floor and lift > 1.3:
            scored.append((n * math.log(lift), w, n, round(lift, 1)))
    return [(w, n, lift) for _, w, n, lift in sorted(scored, reverse=True)]


fame = defaultdict(list)
for ts, cid, n, text, kind in db.execute("SELECT ts, channel_id, n, text, kind FROM fame ORDER BY n DESC"):
    d = datetime.fromtimestamp(ts, tz)
    if d.year == args.year and text and len(fame[d.month]) < 25:
        fame[d.month].append(dict(date=d.date().isoformat(), channel=channels.get(cid, "?"), reactions=n, text=text))

out = Path(args.out)
out.mkdir(exist_ok=True)
for m in sorted(total):
    shared = Counter({w: n for w, n in words[m].items() if len(users[m, w]) >= 3})  # something several people were on about
    data = dict(
        month=f"{args.year}-{m:02d}",
        messages=total[m],
        top_channels=chans[m].most_common(8),
        standout_words=[dict(word=w, uses=n, times_usual_rate=lift, people=len(users[m, w]))
                        for w, n, lift in standout(shared, 8)[:150]],
        most_used_words=words[m].most_common(60),
        busiest_days=[dict(date=day, messages=n, standout_words=[w for w, _, _ in standout(by_day[day], 4)[:25]])
                      for day, n in days[m].most_common(5)],
        most_reacted_messages=fame[m])
    path = out / f"{data['month']}.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{path}  {total[m]:,} messages")
shutil.make_archive(str(out), "zip", out)
print(f"Done. Upload {out}.zip")
