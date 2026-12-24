#!/usr/bin/env python3
"""
den_botlogs.py: what Den Debrief learns from the Den bot itself.

  * the bot's leveling and fireboard data (read from the Pi through the network drive, or a cached copy)
  * the bot's own log channels, read once and boiled down to counts: level-up announcements,
    message edits, member joins and leaves. No message text from those logs is ever stored.
  * the slide statistics built from all of it: XP and levels, edits, comings and goings, the fireboard

XP: the bot gives 10-20 XP per message and a level needs 75 + 100 * (level - 1) XP, so the XP a person
has earned in total follows from their level and the XP towards the next one. The bot keeps only the
current state, so XP earned *this year* is an estimate: from the first level-up announced this year
(exact) plus about 15 XP for each message sent before it. Run  python den_debrief.py --xp-check  to see
how the numbers line up.
"""
import json
import math
import os
import re
import shutil
import sqlite3
import tempfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None

# Levels and the fireboard keep updating until midnight (Sydney) on Christmas. The first refresh at or after that
# moment is the last: it is baked into the database and every later run reuses it, so the Debrief never changes again.
DEFAULT_FREEZE_AT = "2026-12-25 00:00"
FREEZE_TZ = "Australia/Sydney"


def freeze_ts(cfg=None):
    raw = ((cfg or {}).get("debrief", {}) or {}).get("release_at") or DEFAULT_FREEZE_AT
    try:
        dt = datetime.strptime(str(raw)[:16], "%Y-%m-%d %H:%M")
        return int(dt.replace(tzinfo=ZoneInfo(FREEZE_TZ) if ZoneInfo else timezone.utc).timestamp())
    except Exception:  # noqa: BLE001
        return None

SCHEMA = """
CREATE TABLE IF NOT EXISTS levelups(msg INTEGER PRIMARY KEY, user_id INTEGER, level INTEGER, ts INTEGER);
CREATE TABLE IF NOT EXISTS edits(msg INTEGER PRIMARY KEY, user_id INTEGER, ts INTEGER, changed INTEGER);
CREATE TABLE IF NOT EXISTS memberlog(msg INTEGER PRIMARY KEY, user_id INTEGER, ts INTEGER, kind TEXT);
CREATE TABLE IF NOT EXISTS lv_state(user_id INTEGER PRIMARY KEY, level INTEGER, xp INTEGER);
CREATE TABLE IF NOT EXISTS fb_msgs(message_id INTEGER PRIMARY KEY, channel_id INTEGER, reaction TEXT);
CREATE TABLE IF NOT EXISTS fb_fires(message_id INTEGER, user_id INTEGER);
"""

DEFAULT_AVG_XP = 15.0
RACE_SIZE, BOARD_SIZE = 5, 6
DISCORD_EPOCH_MS = 1420070400000


# ---------------------------------------------------------------- the leveling maths (mirrors cogs/leveling.py)
def need(level):
    """XP to get from `level` to the next one."""
    return 75 + 100 * (level - 1)


def cum(level):
    """XP needed to have reached `level`, starting from level 1."""
    n = max(level, 1) - 1
    return 75 * n + 50 * n * (n - 1)


def outlier_ids(rows):
    """Accounts whose level was clearly set by hand (e.g. /setlevel 10001): far above everyone else.
    rows: iterable of (user_id, level). Returns a set of user ids to leave out of every XP stat."""
    rows = sorted(rows, key=lambda r: -r[1])
    out = set()
    for i, (u, lvl) in enumerate(rows):
        nxt = rows[i + 1][1] if i + 1 < len(rows) else 0
        if lvl > 500 and lvl > 3 * max(nxt, 50):
            out.add(u)
        else:
            break
    return out


def total_xp(level, xp):
    return cum(level) + max(xp, 0)


def race_level(level, previous, jump):
    earned_previous = previous - jump
    if level < previous:
        jump = max(0, level - earned_previous)
    elif level - previous > 1:
        jump += level - previous - 1
    return level - jump, level, jump


def clean_levelups(rows, current=None, look_ahead=5, margin=20):
    """Drop temporary manual changes (set to 1 or 1000000, then put back) from one person's level-ups.
    rows: [(ts, level)], oldest first. current: their level in the bot now, if known.
    A change that is never undone (a real reset or grant) is kept."""
    if current:
        rows = [r for r in rows if r[1] <= current + margin]
    out, i = [], 0
    while i < len(rows):
        if out and rows[i][1] != out[-1][1] + 1:
            prev = out[-1][1]
            back = next((j for j in range(i, min(i + look_ahead, len(rows))) if prev < rows[j][1] <= prev + 2), None)
            if back is not None:
                i = back
            elif rows[i][1] == prev:  # announced twice
                i += 1
                continue
        out.append(rows[i])
        i += 1
    return out


def level_for_total(x):
    """The level someone would be at with x XP in total."""
    if x <= 0:
        return 1
    n = int((-25 + math.sqrt(625 + 200 * x)) // 100)
    while cum(n + 2) <= x:
        n += 1
    while n > 0 and cum(n + 1) > x:
        n -= 1
    return n + 1


def snowflake_ts(i):
    return ((int(i) >> 22) + DISCORD_EPOCH_MS) / 1000


# ---------------------------------------------------------------- finding the bot
def find_bot_dir(preferred=None):
    """The bot's folder: preferred/arg, DEN_BOT_DIR, current bot root, Pi path, or network mount."""
    cands = []
    if preferred:
        cands.append(Path(preferred).expanduser())
    if os.environ.get("DEN_BOT_DIR"):
        cands.append(Path(os.environ["DEN_BOT_DIR"]).expanduser())
    # Running inside Botkisser: repo root is the bot folder.
    here = Path(__file__).resolve()
    for parent in [here.parent.parent.parent, Path.cwd()]:
        cands.append(parent)
    cands.append(Path("/home/kousei/code/The-Den-Bot"))
    vol = Path("/Volumes")
    if vol.exists():
        for v in sorted(vol.iterdir()):
            cands += [v / "code/The-Den-Bot", v / "The-Den-Bot", v / "kousei/code/The-Den-Bot"]
    seen = set()
    for c in cands:
        try:
            rp = c.resolve()
        except OSError:
            rp = c
        if rp in seen:
            continue
        seen.add(rp)
        try:
            if (c / "config.json").is_file() and (c / "data").is_dir():
                return c
        except OSError:
            continue
    return None


def _copy_db(src, work, attempts=4):
    """A consistent local copy of a live (WAL mode) SQLite file on a network drive, or None."""
    local = work / (src.name + ".copy")
    wal = Path(str(src) + "-wal")
    for _ in range(attempts):
        for ext in ("", "-wal", "-shm"):
            Path(str(local) + ext).unlink(missing_ok=True)
        try:
            before = src.stat()
            shutil.copyfile(src, local)
            if wal.is_file():
                shutil.copyfile(wal, str(local) + "-wal")
            after = src.stat()
        except OSError:
            continue
        if (before.st_mtime_ns, before.st_size) != (after.st_mtime_ns, after.st_size):
            continue
        try:
            c = sqlite3.connect(local, timeout=30)
            try:
                c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                c.execute("PRAGMA journal_mode=DELETE")
                if c.execute("PRAGMA quick_check").fetchone()[0] == "ok":
                    return local
            finally:
                c.close()
        except sqlite3.Error:
            continue
    return None


def _tables(c):
    return {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}


def meta_get(db, k, default=None):
    r = db.execute("SELECT v FROM meta WHERE k=?", (k,)).fetchone()
    return r[0] if r else default


def meta_set(db, k, v):
    db.execute("INSERT INTO meta(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, str(v)))


def bot_channels(cfg):
    """The channel ids worth reading: {kind: id}."""
    lg, lv = cfg.get("logging", {}) or {}, (cfg.get("leveling", {}) or {}).get("level_up", {}) or {}
    want = {"levelup": lv.get("channel_id"), "edit": lg.get("message_edit_channel"),
            "join": lg.get("member_join_channel"), "leave": lg.get("member_leave_channel")}
    return {k: int(v) for k, v in want.items() if v and str(v).isdigit()}


def refresh_bot_state(db, guild_id, say=print):
    """Copy the bot's current levels and fireboard into the debrief database. Keeps the last copy if the Pi
    can't be reached right now. Returns True if fresh data was read."""
    if meta_get(db, "lv_frozen") == "1":
        say("Bot data: levels and fireboard were baked in at release time and are frozen, so nothing was refreshed.")
        return False
    d = find_bot_dir()
    if d is None:
        say("Bot data: the Pi's folder isn't reachable (mount the network drive, or set DEN_BOT_DIR). "
            "Using the last copy" + (" saved earlier." if db.execute("SELECT 1 FROM lv_state LIMIT 1").fetchone() else
                                     "; there isn't one yet, so the level and fireboard slides are left out."))
        return False
    try:
        cfg = json.loads((d / "config.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        say(f"Bot data: could not read config.json ({e}).")
        cfg = {}
    chans = bot_channels(cfg)
    if chans:
        meta_set(db, "botlog_channels", json.dumps(chans))
    lvcfg = cfg.get("leveling", {}) or {}
    xg = lvcfg.get("xp_gain", {}) or {}
    meta_set(db, "lv_avg", (float(xg.get("min_xp", 10)) + float(xg.get("max_xp", 20))) / 2)
    roles = [int(k) for k in (lvcfg.get("level_roles", {}) or {}) if str(k).isdigit()]
    meta_set(db, "lv_club", max(roles) if roles else "")
    work = Path(tempfile.mkdtemp(prefix="den-bot-"))
    ok = False
    try:
        gid = str(guild_id)
        lv = _copy_db(d / "data" / "leveling.db", work) if (d / "data" / "leveling.db").exists() else None
        if lv:
            c = sqlite3.connect(lv)
            try:
                if "leveling" in _tables(c):
                    rows = c.execute("SELECT user_id, level, xp FROM leveling WHERE CAST(guild_id AS TEXT)=?",
                                     (gid,)).fetchall()
                    db.execute("DELETE FROM lv_state")
                    db.executemany("INSERT OR REPLACE INTO lv_state VALUES(?,?,?)",
                                   [(int(u), int(a or 1), int(b or 0)) for u, a, b in rows])
                    ok = True
                    say(f"Bot data: {len(rows)} members' levels.")
            finally:
                c.close()
        else:
            say("Bot data: could not get a copy of leveling.db.")
        bd = _copy_db(d / "data" / "bot.db", work) if (d / "data" / "bot.db").exists() else None
        if bd:
            c = sqlite3.connect(bd)
            try:
                t = _tables(c)
                if "fireboard_messages" in t:
                    db.execute("DELETE FROM fb_msgs")
                    db.execute("DELETE FROM fb_fires")
                    m = c.execute("SELECT message_id, channel_id, reaction_type FROM fireboard_messages").fetchall()
                    db.executemany("INSERT OR REPLACE INTO fb_msgs VALUES(?,?,?)", m)
                    f = c.execute("SELECT message_id, user_id FROM fireboard_stats").fetchall() \
                        if "fireboard_stats" in t else []
                    db.executemany("INSERT INTO fb_fires VALUES(?,?)", f)
                    ok = True
                    say(f"Bot data: {len(m)} fireboard posts.")
            finally:
                c.close()
        else:
            say("Bot data: could not get a copy of bot.db (the fireboard).")
    except Exception as e:  # noqa: BLE001  never let the Pi stop a render
        say(f"Bot data: failed ({e!r}); using the last copy.")
    finally:
        shutil.rmtree(work, ignore_errors=True)
        db.commit()
    fz = freeze_ts(cfg)
    if ok and fz and datetime.now(timezone.utc).timestamp() >= fz:
        meta_set(db, "lv_frozen", "1")
        db.commit()
        say("Bot data: this was the final refresh (release time has passed). Levels and fireboard are now frozen for good.")
    return ok


# ---------------------------------------------------------------- the bot's log channels
LEVELUP_RE = re.compile(r"<@!?(\d+)>[^\n]*?level\D{0,6}(\d+)", re.I)
EDIT_USER_RE = re.compile(r"\*\*User:\*\*\s*<@!?(\d+)>")
EDIT_RE = re.compile(r"\*\*Before:\*\*(.*?)\n\*\*After:\*\*(.*?)\n\*\*Channel:\*\*", re.S)


def parse_levelup(content):
    m = LEVELUP_RE.search(content or "")
    return (int(m.group(1)), int(m.group(2))) if m else None


def parse_edit(desc):
    """(user id, whether the text really changed), or None. The text itself is dropped on the spot."""
    u = EDIT_USER_RE.search(desc or "")
    e = EDIT_RE.search(desc or "")
    if not u or not e:
        return None
    return int(u.group(1)), int(e.group(1).strip() != e.group(2).strip())


def parse_member(title, desc):
    u = EDIT_USER_RE.search(desc or "")
    t = (title or "").lower()
    if not u:
        return None
    return int(u.group(1)), "join" if "join" in t else "leave" if "left" in t or "leave" in t else None


async def crawl_botlogs(guild, db, year_start, say=print):
    """Read the bot's own log channels since the last run (or the start of the year) and keep counts only."""
    try:
        import discord
    except ImportError:
        return
    cfgd = find_bot_dir()
    chans = {}
    if cfgd:
        try:
            chans = bot_channels(json.loads((cfgd / "config.json").read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass
    if not chans:
        raw = meta_get(db, "botlog_channels")
        chans = json.loads(raw) if raw else {}
    if not chans:
        say("Bot logs skipped: couldn't find the bot's config.json (mount the Pi's drive or set DEN_BOT_DIR).")
        return
    for kind, cid in chans.items():
        ch = guild.get_channel(cid) or guild.get_thread(cid)
        if ch is None:
            try:
                ch = await guild.fetch_channel(cid)
            except Exception as e:  # noqa: BLE001
                say(f"Bot logs: can't open the {kind} log channel ({e}); give the debrief bot View Channel and "
                    f"Read Message History there.")
                continue
        key = f"botlog_last_{cid}"
        last = int(meta_get(db, key, 0) or 0)
        after = discord.Object(id=last) if last else year_start
        n = kept = 0
        newest = last
        try:
            async for m in ch.history(limit=None, after=after, oldest_first=True):
                n += 1
                newest = max(newest, m.id)
                if not m.author.bot:
                    continue
                ts = int(m.created_at.timestamp())
                if kind == "levelup":
                    p = parse_levelup(m.content)
                    if p:
                        db.execute("INSERT OR IGNORE INTO levelups VALUES(?,?,?,?)", (m.id, p[0], p[1], ts))
                        kept += 1
                else:
                    for e in m.embeds:
                        if kind == "edit":
                            p = parse_edit(e.description)
                            if p:
                                db.execute("INSERT OR IGNORE INTO edits VALUES(?,?,?,?)", (m.id, p[0], ts, p[1]))
                                kept += 1
                        else:
                            p = parse_member(e.title, e.description)
                            if p and p[1]:
                                db.execute("INSERT OR IGNORE INTO memberlog VALUES(?,?,?,?)", (m.id, p[0], ts, p[1]))
                                kept += 1
                if n % 2000 == 0:
                    db.commit()
        except discord.Forbidden:
            say(f"Bot logs: no permission to read the {kind} log channel #{ch.name}; give the debrief bot View Channel "
                f"and Read Message History there.")
            continue
        meta_set(db, key, newest)
        db.commit()
        say(f"Bot logs: #{ch.name} ({kind}): read {n:,} posts, kept {kept:,} events.")


# ---------------------------------------------------------------- the slide statistics
def _month(ts, tz, start, end):
    return datetime.fromtimestamp(ts, tz).month - 1 if start <= ts < end else None


def build(db, year, tz, present, name_of, avatar_of, chan_label, welcome=True):
    """Everything the new slides need: {"server": {...}, "users": {uid: {...}}}. Anything without data is left out."""
    start = int(datetime(year, 1, 1, tzinfo=tz).timestamp())
    end = int(datetime(year + 1, 1, 1, tzinfo=tz).timestamp())
    now = int(datetime.now(timezone.utc).timestamp())
    S, users = {}, defaultdict(dict)
    avg = float(meta_get(db, "lv_avg", DEFAULT_AVG_XP) or DEFAULT_AVG_XP)

    def person(u):
        return dict(name=name_of(u), avatar=avatar_of(u))

    # ---------- levels and XP
    state = {u: (a, b) for u, a, b in db.execute("SELECT user_id, level, xp FROM lv_state")}
    bad = outlier_ids((u, a) for u, (a, b) in state.items())
    for u in bad:
        state.pop(u, None)
    ups = defaultdict(list)
    for u, lvl, ts in db.execute("SELECT user_id, level, ts FROM levelups WHERE ts>=? AND ts<? ORDER BY ts", (start, end)):
        if u not in bad:
            ups[u].append((ts, lvl))
    for u in ups:
        ups[u] = clean_levelups(ups[u], state.get(u, (None, 0))[0])
    if state or ups:
        info = {}
        for u in set(state) | set(ups):
            lvl, xp = state.get(u, (None, 0))
            mine = ups.get(u, [])
            now_total = total_xp(lvl, xp) if lvl else (cum(mine[-1][1]) if mine else 0)
            if mine:
                before = db.execute("SELECT COUNT(*) FROM messages WHERE author_id=? AND ts>=? AND ts<?",
                                    (u, start, mine[0][0])).fetchone()[0]
                est, lvl_start = avg * before + max(0, now_total - cum(mine[0][1])), mine[0][1] - 1
            else:
                n = db.execute("SELECT COUNT(*) FROM messages WHERE author_id=? AND ts>=? AND ts<?",
                               (u, start, end)).fetchone()[0]
                est, lvl_start = avg * n, (lvl or 1)
            if now_total:
                est = min(est, now_total)
            info[u] = dict(xp=est, ups=mine, start=lvl_start, now=lvl or (mine[-1][1] if mine else 1),
                           peak=max([lvl or 0] + [l for _, l in mine]))
        named = sorted((u for u in info if present(u) and info[u]["xp"] > 0), key=lambda u: -info[u]["xp"])
        total = sum(v["xp"] for v in info.values())
        lv = dict(total=round(total), den=level_for_total(total), avg=round(avg),
                  ups=sum(len(v["ups"]) for v in info.values()), people=sum(1 for v in info.values() if v["xp"] > 0))
        lv["board"] = [dict(person(u), level=info[u]["now"], xp=round(info[u]["xp"])) for u in named[:BOARD_SIZE]]
        # the race: each month's end level for the top few
        def month_levels(u):
            v = []
            for m in range(12):
                m_end = int(datetime(year + (m == 11), (m + 1) % 12 + 1, 1, tzinfo=tz).timestamp())
                if m_end - 86400 * 28 > now:
                    v.append(None)
                    continue
                lvl, jump, prev = info[u]["start"], 0, info[u]["start"]
                for ts, l in info[u]["ups"]:
                    earned, prev, jump = race_level(l, prev, jump)
                    if ts < m_end:
                        lvl = earned
                v.append(lvl)
            return v

        race = [dict(person(u), v=month_levels(u)) for u in named[:RACE_SIZE]]
        lv["race"] = race if len(race) >= 2 and any(info[u]["ups"] for u in named[:RACE_SIZE]) else []
        # awards: one trophy each, spread around
        pool = [u for u in info if present(u)]
        climb = sorted((u for u in pool if info[u]["ups"]), key=lambda u: (-len(info[u]["ups"]), info[u]["ups"][-1][0]))
        sprint = []
        for u in pool:
            seq = info[u]["ups"]
            gaps = [(b[0] - a[0], b[1]) for a, b in zip(seq, seq[1:]) if b[1] >= 5 and b[1] == a[1] + 1]
            if gaps:
                g = min(gaps)
                sprint.append((g[0], u, g[1]))
        sprint.sort()
        board = named
        awards, taken = [], set()
        for key, cands, val, extra in (
                ("climber", climb, lambda u: len(info[u]["ups"]), lambda u: {}),
                ("sprinter", [u for _, u, _ in sprint], lambda u: next(g for g, x, _ in sprint if x == u),
                 lambda u: dict(level=next(l for _, x, l in sprint if x == u))),
                ("xp", board, lambda u: round(info[u]["xp"]), lambda u: {})):
            for u in cands[:5]:
                if u not in taken or key == "xp":  # XP champion is always the real top
                    taken.add(u)
                    awards.append(dict(key=key, **person(u), v=val(u), **extra(u)))
                    break
        lv["awards"] = awards
        club = meta_get(db, "lv_club")
        if club and str(club).isdigit():
            club = int(club)
            first = sorted((ts, u) for u, seq in ups.items() if present(u) for ts, l in seq if l == club)
            lv["club"] = dict(level=club, n=sum(1 for a, _ in state.values() if a >= club),
                              first=dict(person(first[0][1]), date=datetime.fromtimestamp(first[0][0], tz).date().isoformat())
                              if first else None)
        S["lv"] = lv
        for rank, u in enumerate(named, 1):
            if present(u):
                i = info[u]
                users[u]["lv"] = dict(xp=round(i["xp"]), ups=len(i["ups"]), start=i["start"], now=i["now"],
                                      peak=i["peak"], rank=rank, of=len(named),
                                      m=month_levels(u) if i["ups"] else None)

    # ---------- message edits ("typos")
    if db.execute("SELECT 1 FROM edits LIMIT 1").fetchone():
        months, per = [0] * 12, Counter()
        for u, ts in db.execute("SELECT user_id, ts FROM edits WHERE changed=1 AND ts>=? AND ts<?", (start, end)):
            m = _month(ts, tz, start, end)
            months[m] += 1
            per[u] += 1
        n = sum(months)
        msgs = db.execute("SELECT COUNT(*) FROM messages WHERE ts>=? AND ts<?", (start, end)).fetchone()[0]
        S["ed"] = dict(n=n, months=months, per=round(msgs / n) if n else 0,
                       top=[dict(person(u), n=c) for u, c in per.most_common() if present(u)][:3])
        for u, c in per.items():
            if present(u):
                users[u]["ed"] = c

    # ---------- people coming and going (framed kindly: new faces, and the Den's size)
    log = db.execute("SELECT user_id, ts, kind FROM memberlog WHERE ts>=? AND ts<?", (start, end)).fetchall()
    raw = meta_get(db, "members")
    members = json.loads(raw) if raw else {}
    joined = {}
    for u, ts, kind in log:
        if kind == "join":
            joined[u] = min(ts, joined.get(u, ts))
    for u, ts in members.items():
        if start <= int(ts) < end:
            joined.setdefault(int(u), int(ts))
    left = {u for u, _, kind in log if kind == "leave" and not present(u)}  # still gone (not back, not deleted-and-named)
    if joined or left:
        jm = [0] * 12
        for ts in joined.values():
            jm[_month(ts, tz, start, end)] += 1
        msgs_by = dict(db.execute("SELECT author_id, COUNT(*) FROM messages WHERE ts>=? AND ts<? GROUP BY author_id",
                                  (start, end)).fetchall())
        here = [u for u in joined if present(u)]
        cg = dict(joined=len(joined), left=len(left) if log else None, months=jm,
                  stayed=len(here), hello=sum(1 for u in here if msgs_by.get(u, 0) >= 1),
                  regulars=sum(1 for u in here if msgs_by.get(u, 0) >= 100), crew=[])
        if welcome:
            crew = Counter()
            for u, ts in joined.items():
                if not present(u):
                    continue
                f = db.execute("SELECT id, ts FROM messages WHERE author_id=? AND ts>=? ORDER BY ts LIMIT 1",
                               (u, ts)).fetchone()
                if not f or f[1] - ts > 3 * 86400:
                    continue
                r = db.execute("SELECT author_id FROM messages WHERE reply_msg=? AND author_id!=? ORDER BY ts LIMIT 1",
                               (f[0], u)).fetchone()
                if r and present(r[0]):
                    crew[r[0]] += 1
            cg["crew"] = [dict(person(u), n=c) for u, c in crew.most_common(3)]
            cg["greeted"] = sum(crew.values())
            for u, c in crew.items():
                users[u]["wc"] = c
        S["cg"] = cg

    # ---------- the fireboard
    fb = [(m, c) for m, c in db.execute("SELECT message_id, channel_id FROM fb_msgs")
          if start <= snowflake_ts(m) < end]
    if fb:
        authors, mons, chans = Counter(), [0] * 12, Counter()
        lost, unknown = 0, chan_label(-1)
        for mid, cid in fb:
            mons[_month(snowflake_ts(mid), tz, start, end)] += 1
            if chan_label(cid) != unknown:
                chans[chan_label(cid)] += 1
            r = db.execute("SELECT author_id FROM messages WHERE id=?", (mid,)).fetchone()
            if r:
                authors[r[0]] += 1
            else:
                lost += 1
        ids = {m for m, _ in fb}
        gave = Counter(u for m, u in db.execute("SELECT message_id, user_id FROM fb_fires") if m in ids)
        S["fb"] = dict(n=len(fb), months=mons, hot=max(range(12), key=lambda i: mons[i]),
                       top=[dict(person(u), n=c) for u, c in authors.most_common() if present(u)][:5],
                       chan=list(chans.most_common(1)[0]) if chans else None,
                       givers=[dict(person(u), n=c) for u, c in gave.most_common() if present(u)][:3],
                       known=len(fb) - lost)
        for u, c in authors.items():
            if present(u):
                users[u].setdefault("fb", {})["n"] = c
        for u, c in gave.items():
            if present(u):
                users[u].setdefault("fb", {})["gave"] = c
    return dict(server=S, users=dict(users))


def xp_check(db, year, tz, say=print):
    """Do the bot's XP totals look like they were earned this year, or did levels carry over from before?"""
    start = int(datetime(year, 1, 1, tzinfo=tz).timestamp())
    end = int(datetime(year + 1, 1, 1, tzinfo=tz).timestamp())
    avg = float(meta_get(db, "lv_avg", DEFAULT_AVG_XP) or DEFAULT_AVG_XP)
    allrows = db.execute("SELECT user_id, level, xp FROM lv_state").fetchall()
    if not allrows:
        say("No level data yet: mount the Pi's drive and run a render (or a normal run) first.")
        return
    bad = outlier_ids((u, a) for u, a, b in allrows)
    for u, a, b in allrows:
        if u in bad:
            say(f"Left out (level set by hand?):   user {u} is at level {a:,} ({total_xp(a, b):,.0f} XP). "
                "Ignored in every XP stat.")
    state = [(a, b) for u, a, b in allrows if u not in bad]
    life = sum(total_xp(a, b) for a, b in state)
    msgs = db.execute("SELECT COUNT(*) FROM messages WHERE ts>=? AND ts<?", (start, end)).fetchone()[0]
    expect = avg * msgs
    first = db.execute("SELECT MIN(ts), MAX(ts), COUNT(*) FROM levelups WHERE ts>=? AND ts<?", (start, end)).fetchone()
    say(f"Levels in the bot's database:    {len(state)} members, {life:,.0f} XP in total (lifetime)")
    say(f"Messages read this year:         {msgs:,} (about {expect:,.0f} XP at {avg:g} XP each)")
    ratio = life / expect if expect else 0
    say(f"Lifetime XP / this year's XP:    {ratio:.2f}")
    if first[2]:
        say(f"Level-up announcements read:     {first[2]:,}, from {datetime.fromtimestamp(first[0], tz).date()} "
            f"to {datetime.fromtimestamp(first[1], tz).date()}")
    else:
        say("Level-up announcements read:     none yet (run a normal crawl; the level-up channel is read at the end)")
    if ratio < 1.25:
        say("Verdict: close to 1, so levels were (about) all earned this year. XP slides will be near exact.")
    else:
        say("Verdict: well above 1, so a lot of the XP predates this year. XP slides use the estimate described at the "
            "top of den_botlogs.py (exact from each person's first level-up of the year).")
    say("(Admin commands like /setlevel and /addxp also change levels, and messages in channels the debrief doesn't "
        "read still earn XP, which pushes the ratio up a little either way.)")
