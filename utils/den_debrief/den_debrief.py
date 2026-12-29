#!/usr/bin/env python3
"""
Den Debrief: a "Spotify Wrapped" for your Discord server.

Crawls the server's history with a bot you invite yourself, keeps everything
(metadata and counts only) in a SQLite file, and writes a self-contained
tap-through story: one page for the server plus one page per active person.
Run it again whenever you like (e.g. nightly): it only fetches what's new.

Files (keep them together in one folder)
  den_debrief.py             this script
  den_debrief_template.html  the page engine; the script fills in the data
  den_debrief_music.js       the procedural soundtrack; the script copies it into every page
  den_debrief_strings.json   every line of copy, plus the gentle and spicy variants
  den_botlogs.py             the bot's levels, fireboard and log channels (level, edit, join/leave and fireboard slides)
  den_words.py               which words are interesting enough to show (tune with den_words.json; see --word-report)
  den_review.py              sensitive channels and per-stat disallowed words (see --review)
  den_debrief_snapshot.py    copies and formats the bot's analytics.db (Pi, network drive or local copy)
  presence_metrics.py        turns that formatted database into the presence and games slides
  den_tz.py                  works out each person's own timezone (see --tz-file)
  den_geo.py, den_geo.json   the globe slide: zone locations, country names, dotted world map
  den_timezones.csv          the timezone sheet: overrides, evidence and inferred guesses per person
  strings_xx.json            created by --lang xx: the cached translation
  den_debrief.db             created on first run
  den-debrief/               output: index.html, u/<token>.html, assets/, links.txt

Setup
  1. pip install discord.py pillow     (pillow is optional: it pre-computes colours)
  2. discord.com/developers -> your application -> Bot: enable "Message Content
     Intent" and "Server Members Intent". Invite with View Channels + Read Message History.
  3. Put DISCORD_TOKEN=..., DISCORD_GUILD=<server id> and DEN_TZ=Australia/Sydney in a file
     called .env next to this script (chmod 600 it). Without one it asks for the token.

Run
  python den_debrief.py            (reads the .env; or pass --guild ID --tz Australia/Sydney)
      first run = full backfill of the year; later runs = new messages only
  python den_debrief.py --guild 123... --render-only
      rebuild every page from the database without touching Discord
      (use this while tweaking the template or any wording)
  --tone gentle | spicy            softer or meaner teasing lines
  --lang es | fr | ja | ...        translate the copy with the Anthropic API (needs ANTHROPIC_API_KEY
                                   in the environment or .env; only the fixed copy is sent, never
                                   names or messages). Cached, so later runs only send changed lines.

Privacy defaults
  * Channels that most members can't see (admin/staff channels) and age-restricted
    channels are skipped entirely: not crawled, and anything stored earlier is purged.
    "Most" is --public-threshold (default 0.5). Opt in to everything with
    --include-private. Skip more with --exclude 111,222. The log lists what was left out.
  * Channel picker: after the channels are found, an arrow-key list (grouped by category)
    lets you choose what to read. Up/Down move, Left ignores, Right reads, Space toggles,
    a / n select all / none, Enter starts the crawl, q or Esc cancels. Categories named
    like *tickets*, *staff*, *admin* or *entrance* start out ignored (--ignore-categories
    changes the words). Your choices are saved, so the next run starts from them;
    --no-menu (or running without a terminal, e.g. cron) reuses them without asking.
    Ignored channels are purged from the database like any other excluded channel.
  * Bots and webhooks are ignored.
  * People who have left the server (and deleted accounts) still count towards server totals but
    are never named: no awards, lists, duos, soulmates, cards or pages. Every current member gets a
    page and a card, including those who never posted or were never seen online (those get
    teased). This relies on the member list saved by a normal (not --render-only) run.
  * WHAT PEOPLE CAN SEE ABOUT EACH OTHER: every page (the server one too) carries a trading card
    for every chatter: name, avatar, rank, message/reaction/active-day counts, signature word,
    home channel, peak hour and favourite emoji. Personal pages use the same cards for Den Party
    (which also compares typical first message after 5am and words that 3+ people use) and for the
    server soulmate, whose name and card number are not written into the page (only a hash used
    to check guesses). The server page also names the top reply duos and who broke the longest
    silence.
  * PRESENCE AND GAMES (optional): hours around and most-spotted games come from the bot's
    analytics.db via den_debrief_snapshot.py. They are estimates and sightings, never exact
    online time or hours played. Only people who already have a trading card can be named
    (everyone else shows as "Mystery member"), and message counts in those slides come from
    this database, so hidden channels never leak in. Each card back also shows hours around and
    a top game. Use --presence-optout 111,222 (or DEN_PRESENCE_OPTOUT in .env) to keep members
    out of every named presence and games slide and off the card backs; --no-presence drops the
    whole feature. If no analytics database can be found the slides are simply left out.
  * Message text is only kept for messages with 5+ reactions (the "most-reacted"
    slide). --no-quotes stops even that.
  * Per-person pages have unguessable file names (see den-debrief/links.txt).
    A person's page contains the server stats, their own, and everyone's card.

Upgrading an older database
  Soulmates, reply duos and the day-by-day words need data older versions didn't keep. The next
  crawl re-reads each channel's history once to fill it in (counts you already have are left alone,
  so expect it to take about as long as the first run). It resumes if stopped. Until it finishes,
  those slides are left out.

Nightly behaviour
  Each run re-reads the last --rescan-days days (default 7) so late reactions
  and edits are picked up. Messages deleted inside that window drop out of the
  counts; older ones stay counted.

Speed and progress
  * Channels are read --workers at a time (default 6). Discord rate-limits each channel
    separately, so reading several at once is much faster than one after another.
  * Channels with nothing new since the last run (and nothing recent enough to re-scan)
    are skipped without a single request, and old archived threads are not walked.
  * Progress is saved every 10,000 messages. Stop a run any time with Ctrl-C and run it
    again: it carries on from where it got to instead of starting that channel over.
  * In a terminal you get a live display (progress bars, speed, ETA, what each worker is
    reading). With no terminal (cron, a pipe) or --no-ui you get plain timestamped lines
    plus a status line every 30 seconds. Every log line starts with a date and time.
"""
import argparse
import asyncio
import atexit
import base64
import getpass
import json
import math
import os
import re
import secrets
import shutil
import sqlite3
import sys
import threading
import time
import traceback
import urllib.request
from collections import Counter, defaultdict, deque
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

try:
    import discord
except ImportError:  # --render-only works without it
    discord = None
try:
    from PIL import Image
except ImportError:
    Image = None
try:  # per-person timezones are optional: without den_tz.py everyone uses --tz
    from den_tz import TzResolver
except ImportError:
    TzResolver = None
import den_noises

try:  # the globe slide is optional: without den_geo.py / den_geo.json it is left out
    from den_geo import build_globe
except ImportError:
    build_globe = None
try:  # level, edit, join/leave and fireboard slides come from the bot (den_botlogs.py); optional like the others
    import den_botlogs as botlogs
except ImportError:
    botlogs = None
try:  # presence and games slides are optional: without these two files they are left out
    from den_debrief_snapshot import cleanup_analytics_snapshot, create_analytics_snapshot
    from presence_metrics import build as build_presence
except ImportError:
    cleanup_analytics_snapshot = create_analytics_snapshot = build_presence = None

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE / "den_debrief_template.html"
MUSIC = HERE / "den_debrief_music.js"
AMBIENT = HERE / "den_debrief_ambient.js"   # the moving background, shared by the countdown and the debrief
TEASER = HERE / "den_debrief_teaser.html"   # the countdown page shown before the release time

_print = print
_live = None  # the Live dashboard while it is on screen; log lines then print above it


def _safe_print_text(text: str, *, end: str = "\n", file=None, flush: bool = True):
    target = file or sys.stdout
    try:
        _print(text, end=end, file=file, flush=flush)
        return
    except UnicodeEncodeError:
        try:
            enc = getattr(target, "encoding", None) or "utf-8"
            data = (text + end).encode(enc, errors="replace")
            buf = getattr(target, "buffer", None)
            if buf is not None:
                buf.write(data)
                if flush:
                    target.flush()
                return
        except Exception:
            pass
        _print(text.encode("ascii", errors="replace").decode("ascii"), end=end, file=file, flush=flush)


def print(*args, sep=" ", end="\n", file=None, flush=True):  # noqa: A001
    """Same as the built-in print, but every non-empty line starts with [YYYY-MM-DD HH:MM:SS]."""
    stamp = datetime.now().strftime("[%Y-%m-%d %H:%M:%S] ")
    text = sep.join(str(a) for a in args)
    text = "\n".join(stamp + line if line.strip() else line for line in text.split("\n"))
    if _live is not None and file is None:
        _live.log(text)
    else:
        _safe_print_text(text, end=end, file=file, flush=flush)

# ---------------------------------------------------------------- word rules
from den_words import STOP, boring  # noqa: E402  (what counts as a boring word; tune in den_words.json)
import den_review  # noqa: E402  (sensitive channels and per-stat disallowed words; see --review)

# Who gets a favourite ("signature") word. A word qualifies if it is used 10+ times and is at least a sliver of
# the server's use of it (so "love", which everyone says, can't win), or, for quiet people, if it is used 3+ times
# and they account for a quarter of the server's use of it (a rare word that is clearly theirs).
SIG_MIN_USES, SIG_MIN_SHARE = 10, 0.03
SIG_QUIET_USES, SIG_QUIET_SHARE = 3, 0.25


def sig_ok(n, share):
    return (n >= SIG_MIN_USES and share >= SIG_MIN_SHARE) or (n >= SIG_QUIET_USES and share >= SIG_QUIET_SHARE)

URL_RE = re.compile(r"https?://(?:www\.)?([^\s/<>]+)[^\s<>]*", re.I)
CUSTOM_RE = re.compile(r"<(a?):(\w+):(\d+)>")
MENTION_RE = re.compile(r"<(?:@[!&]?|#)\d+>")
_E = "[\u2600-\u27BF\U0001F300-\U0001FAFF]"
_MOD = "[\uFE0F\U0001F3FB-\U0001F3FF]?"
UNI_RE = re.compile(rf"[\U0001F1E6-\U0001F1FF]{{2}}|{_E}{_MOD}(?:\u200D{_E}{_MOD})*")
TOKEN_RE = re.compile(r"[^\W_][\w'\u2019]*")
WORD_RE = re.compile(r"[a-z][a-z']*")
GIF_DOMAINS = {"tenor.com", "klipy.com", "giphy.com", "gfycat.com", "imgur.com/gif"}
GIF_URL_RE = re.compile(r"https?://(?:www\.|media\d*\.|c\.)?(?:tenor|klipy|giphy|gfycat)\.com/[^\s<>]*", re.I)
GIF_STOP = {"gif", "gifs", "view", "tenor", "giphy", "klipy", "media", "the", "and", "with", "for", "from", "that", "this",
            "you", "your", "are", "was", "its", "but", "not", "can", "has", "have", "gifv", "mp4", "webp", "sticker", "stickers"}


def gif_keywords(url):
    """Keywords from a GIF link's own slug: tenor.com/view/cat-dancing-gif-12345 -> cat, dancing."""
    path = url.split("?")[0].split("#")[0].rstrip("/")
    seg = path.split("/")[-1] if "/" in path else ""
    out = []
    for tok in re.split(r"[-_+]", seg.lower()):
        if not tok.isalpha() or len(tok) < 3 or tok in GIF_STOP:
            continue
        out.append(tok)
    return list(dict.fromkeys(out))[:6]

STARTER_GAP = 3 * 3600
FAME_MIN_REACTS = 5
DAY_STARTS = 5 * 60  # minutes after midnight
CHECKPOINT = 10_000  # messages per channel held in memory before they are saved to the database

# ---------------------------------------------------------------- database
SCHEMA = """
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS firsts(user_id INTEGER PRIMARY KEY, ts INTEGER);
CREATE TABLE IF NOT EXISTS channels(
  id INTEGER PRIMARY KEY, name TEXT, parent_id INTEGER, skip INTEGER DEFAULT 0,
  reason TEXT, last_id INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY, name TEXT, avatar TEXT, avatar_src TEXT, avatar_file TEXT,
  pal TEXT, token TEXT);
CREATE TABLE IF NOT EXISTS messages(
  id INTEGER PRIMARY KEY, channel_id INTEGER, author_id INTEGER, ts INTEGER, day TEXT,
  words INTEGER, reacts INTEGER, reply INTEGER, file INTEGER, links INTEGER,
  gifs INTEGER, emoji INTEGER, starter INTEGER, reply_msg INTEGER, reply_uid INTEGER);
CREATE TABLE IF NOT EXISTS hwords(
  channel_id INTEGER, day TEXT, user_id INTEGER, word TEXT, n INTEGER,
  PRIMARY KEY(channel_id, day, user_id, word)) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS ix_msg_ch ON messages(channel_id, ts);
CREATE INDEX IF NOT EXISTS ix_msg_au ON messages(author_id);
CREATE TABLE IF NOT EXISTS words(
  channel_id INTEGER, day TEXT, user_id INTEGER, word TEXT, n INTEGER,
  PRIMARY KEY(channel_id, day, user_id, word)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS emoji(
  channel_id INTEGER, day TEXT, user_id INTEGER, key TEXT, url TEXT, n INTEGER,
  PRIMARY KEY(channel_id, day, user_id, key)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS react_emoji(
  channel_id INTEGER, day TEXT, key TEXT, url TEXT, n INTEGER,
  PRIMARY KEY(channel_id, day, key)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS emoji_map(
  key TEXT PRIMARY KEY, eid INTEGER, animated INTEGER, file TEXT);
CREATE TABLE IF NOT EXISTS domains(
  channel_id INTEGER, day TEXT, domain TEXT, n INTEGER,
  PRIMARY KEY(channel_id, day, domain)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS gifwords(
  channel_id INTEGER, day TEXT, word TEXT, n INTEGER,
  PRIMARY KEY(channel_id, day, word)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS mentions(
  channel_id INTEGER, day TEXT, user_id INTEGER, n INTEGER,
  PRIMARY KEY(channel_id, day, user_id)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS fame(
  id INTEGER PRIMARY KEY, channel_id INTEGER, author_id INTEGER, ts INTEGER, day TEXT,
  n INTEGER, text TEXT, kind TEXT, media_src TEXT, media TEXT);
"""
PER_CHANNEL_TABLES = ["messages", "words", "emoji", "react_emoji", "domains", "mentions", "fame", "hwords", "gifwords", "noises"]


def open_db(path):
    db = sqlite3.connect(path, check_same_thread=False)  # asset download runs in a worker thread
    if botlogs:
        db.executescript(botlogs.SCHEMA)
    db.create_function("boring", 1, boring, deterministic=True)  # so word stats can skip filler already stored
    db.executescript(SCHEMA)
    db.executescript(den_noises.SCHEMA)
    # columns added since the first version
    for table, col, kind in (("messages", "reply_msg", "INTEGER"), ("messages", "reply_uid", "INTEGER"),
                             ("channels", "extra_last", "INTEGER DEFAULT 0"),
                             ("channels", "extra_done", "INTEGER DEFAULT 0")):
        if col not in [r[1] for r in db.execute(f"PRAGMA table_info({table})")]:
            db.execute(f"ALTER TABLE {table} ADD COLUMN {col} {kind}")
    db.commit()
    return db


def meta_get(db, k, default=None):
    r = db.execute("SELECT v FROM meta WHERE k=?", (k,)).fetchone()
    return r[0] if r else default


def meta_set(db, k, v):
    db.execute("INSERT INTO meta(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, str(v)))


def purge_channel(db, cid, from_day=None):
    """Delete stored data for a channel (all of it, or from a UTC day onward)."""
    for t in PER_CHANNEL_TABLES:
        if from_day:
            db.execute(f"DELETE FROM {t} WHERE channel_id=? AND day>=?", (cid, from_day))
        else:
            db.execute(f"DELETE FROM {t} WHERE channel_id=?", (cid,))


# ---------------------------------------------------------------- small helpers
def clean_name(n):
    """'Display Name [tag] 🐾' -> 'Display Name' (falls back to the raw name)."""
    s = re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", n or "")
    s = re.sub(r"^[^\w]+|[^\w]+$", "", s.strip())
    s = re.sub(r"\s+", " ", s).strip()
    return s or (n or "someone").strip() or "someone"


def clean_channel(n):
    s = re.sub(r"^[^\w]+", "", n or "")
    return s or n


def nice_up(x):
    if x <= 0:
        return 10
    e = 10 ** int(math.floor(math.log10(x)))
    for m in (1, 2, 2.5, 5, 10):
        if m * e >= x:
            return int(m * e)
    return int(10 * e)


def slider(v):
    """A guessing-game slider range that brackets v without giving it away."""
    mx = max(nice_up(v * 2.4), 100)
    step = max(1, 10 ** (len(str(mx)) - 3))
    val = max(step, int(mx * 0.3) // step * step)
    return dict(min=step, max=mx, step=step, val=val)


def wbucket(w):
    return 0 if w == 1 else 1 if w <= 3 else 2 if w <= 6 else 3 if w <= 12 else 4 if w <= 25 else 5


def pct(n, d, nd=0):
    return round(n * 100 / d, nd) if d else 0


def download(url, path, maxbytes=8_000_000):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "DenDebrief/2.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            data = r.read(maxbytes + 1)
        if len(data) > maxbytes:
            return False
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return True
    except Exception as e:  # noqa: BLE001
        print(f"  (couldn't download {url[:70]}...: {e})", flush=True)
        return False


def palette(path):
    """Three dominant vivid colours of an image, same idea as the in-browser fallback."""
    if Image is None:
        return None
    try:
        im = Image.open(path).convert("RGBA").resize((32, 32))
        b = {}
        raw = im.tobytes()
        for i in range(0, len(raw), 4):
            r, g, bl, a = raw[i:i + 4]
            hi, lo = max(r, g, bl), min(r, g, bl)
            if a < 200 or hi - lo < 45 or hi < 70:
                continue
            e = b.setdefault((r >> 6, g >> 6, bl >> 6), [0, 0, 0, 0])
            e[0] += r; e[1] += g; e[2] += bl; e[3] += 1
        top = sorted(b.values(), key=lambda e: -e[3])[:3]
        cols = [f"rgb({e[0] // e[3]},{e[1] // e[3]},{e[2] // e[3]})" for e in top]
        dflt = ["#7c5cff", "#ff5c9a", "#ffb347"]
        while len(cols) < 3:
            cols.append(dflt[len(cols)])
        return cols
    except Exception as e:  # noqa: BLE001
        print(f"  (palette failed for {path.name}: {e})", flush=True)
        return None


def ext_of(url, default="png"):
    m = re.search(r"\.(png|jpe?g|gif|webp)$", url.split("?")[0], re.I)
    return (m.group(1).lower() if m else default).replace("jpeg", "jpg")


# ---------------------------------------------------------------- ingest
class Batch:
    """Everything collected from one channel before it's written in one go."""

    def __init__(self):
        self.msgs, self.fame = [], []
        self.words, self.emoji, self.domains, self.mentions = Counter(), Counter(), Counter(), Counter()
        self.emoji_url, self.react, self.react_url = {}, Counter(), {}
        self.gifwords = Counter()  # keywords from GIF link slugs, by day
        self.hwords = Counter()  # like words, but by UTC hour so "which local day" can be worked out
        self.users = {}
        self.noises = []


def custom_emoji_url(eid, animated):
    return f"https://cdn.discordapp.com/emojis/{eid}.{'gif' if animated else 'png'}?size=128"


def media_for(m):
    """(kind, remote url) for the picture to show if this message hits the hall of fame."""
    for e in m.embeds:
        prov = (getattr(e.provider, "name", "") or "").lower() if e.provider else ""
        if prov in ("tenor", "giphy", "klipy") or (e.url and any(d in e.url for d in GIF_DOMAINS)):
            u = (e.thumbnail.url if e.thumbnail else None) or (e.image.url if e.image else None)
            return "gif", u
    for a in m.attachments:
        if (a.content_type or "").startswith("image/"):
            return "image", a.url
    for e in m.embeds:
        u = (e.image.url if e.image else None) or (e.thumbnail.url if e.thumbnail else None)
        if u:
            return "image", u
    return "text", None


def countable(m):
    ok = (discord.MessageType.default, discord.MessageType.reply)
    return not (getattr(m.author, "bot", False) or m.webhook_id or m.type not in ok)


def reply_target(m):
    """(replied-to message id, its author's id). Either can be None (not a reply, deleted, or a bot)."""
    ref = getattr(m, "reference", None)
    if m.type != discord.MessageType.reply or ref is None:
        return None, None
    author = getattr(getattr(ref, "resolved", None), "author", None)
    return ref.message_id, None if author is None or author.bot else author.id


def words_of(text):
    """The words of a message that count towards word stats."""
    rest = MENTION_RE.sub(" ", URL_RE.sub(" ", CUSTOM_RE.sub(" ", text)))
    return [t for t in WORD_RE.findall(rest.lower().replace("\u2019", "'"))
            if "'" not in t and not boring(t)]


def ingest(m, b, guild, state, keep_text=True):
    """Fold one discord.Message into the batch. `state` holds per-channel previous timestamp."""
    a = m.author
    if not countable(m):
        return
    ts = int(m.created_at.timestamp())
    day = datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d")
    cid = m.channel.id
    text = m.content or ""

    if a.id not in b.users:
        who = (guild.get_member(a.id) if guild else None) or a
        av = who.display_avatar.replace(size=128, static_format="png").url
        b.users[a.id] = (who.display_name, str(av))

    # emoji: custom first, then unicode in what's left
    n_emoji = 0
    for anim, name, eid in CUSTOM_RE.findall(text):
        key = f":{name}:"
        b.emoji[(day, a.id, key)] += 1
        b.emoji_url[key] = custom_emoji_url(eid, bool(anim))
        n_emoji += 1
    rest = CUSTOM_RE.sub(" ", text)
    links = URL_RE.findall(rest)
    for gu in GIF_URL_RE.findall(rest):
        for kw in gif_keywords(gu):
            b.gifwords[(day, kw)] += 1
    rest = URL_RE.sub(" ", rest)
    rest = MENTION_RE.sub(" ", rest)
    for u in UNI_RE.findall(rest):
        b.emoji[(day, a.id, u)] += 1
        n_emoji += 1

    # links / gifs
    gifs = 0
    for d in links:
        d = d.lower()
        b.domains[(day, d)] += 1
        if d in GIF_DOMAINS:
            gifs += 1
    nfiles = len(m.attachments)
    gifs += sum(1 for x in m.attachments if (x.filename or "").lower().endswith(".gif"))

    # words
    toks = TOKEN_RE.findall(UNI_RE.sub(" ", rest))
    nwords = len(toks)
    hour = datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H")
    for t in words_of(text):
        b.words[(day, a.id, t)] += 1
        b.hwords[(hour, a.id, t)] += 1

    b.noises += [(cid, day, m.id, a.id, ts, k, w, n) for (k, w), n in den_noises.find(text).items()]

    # reactions
    nreact = 0
    for r in m.reactions:
        nreact += r.count
        e = r.emoji
        if isinstance(e, str):
            key, url = e, None
        else:
            key = f":{e.name}:"
            url = custom_emoji_url(e.id, getattr(e, "animated", False)) if getattr(e, "id", None) else None
        b.react[(day, key)] += r.count
        if url:
            b.react_url[key] = url

    # mentions of other people
    for u in {x.id for x in m.mentions if not getattr(x, "bot", False) and x.id != a.id}:
        b.mentions[(day, u)] += 1

    prev = state.get(cid)
    starter = 1 if (prev is None or ts - prev > STARTER_GAP) else 0
    state[cid] = ts
    is_reply = 1 if m.type == discord.MessageType.reply else 0
    b.msgs.append((m.id, cid, a.id, ts, day, nwords, nreact, is_reply, nfiles, len(links), gifs, n_emoji, starter,
                   *reply_target(m)))

    if nreact >= FAME_MIN_REACTS:
        kind, media = media_for(m)
        snippet = ""
        if keep_text:
            snippet = re.sub(r"\s+", " ", MENTION_RE.sub("", URL_RE.sub("", CUSTOM_RE.sub("", text)))).strip()[:140]
        b.fame.append((m.id, cid, a.id, ts, day, nreact, snippet, kind, media, None))


def flush(db, b):
    db.executemany("INSERT OR REPLACE INTO noises VALUES(?,?,?,?,?,?,?,?)", b.noises)
    db.executemany("INSERT OR REPLACE INTO messages VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", b.msgs)
    # aggregates carry channel_id; every message in a batch shares one channel
    cid = b.msgs[0][1] if b.msgs else None
    if cid is not None:
        up = "DO UPDATE SET n=n+excluded.n"
        db.executemany(f"INSERT INTO words VALUES(?,?,?,?,?) ON CONFLICT(channel_id,day,user_id,word) {up}",
                       [(cid, d, u, w, n) for (d, u, w), n in b.words.items()])
        db.executemany(f"INSERT INTO hwords VALUES(?,?,?,?,?) ON CONFLICT(channel_id,day,user_id,word) {up}",
                       [(cid, d, u, w, n) for (d, u, w), n in b.hwords.items()])
        db.executemany(f"INSERT INTO emoji VALUES(?,?,?,?,?,?) ON CONFLICT(channel_id,day,user_id,key) {up}",
                       [(cid, d, u, k, b.emoji_url.get(k), n) for (d, u, k), n in b.emoji.items()])
        db.executemany(f"INSERT INTO react_emoji VALUES(?,?,?,?,?) ON CONFLICT(channel_id,day,key) {up}",
                       [(cid, d, k, b.react_url.get(k), n) for (d, k), n in b.react.items()])
        db.executemany(f"INSERT INTO domains VALUES(?,?,?,?) ON CONFLICT(channel_id,day,domain) {up}",
                       [(cid, d, dom, n) for (d, dom), n in b.domains.items()])
        db.executemany(f"INSERT INTO gifwords VALUES(?,?,?,?) ON CONFLICT(channel_id,day,word) {up}",
                       [(cid, d, w, n) for (d, w), n in b.gifwords.items()])
        db.executemany(f"INSERT INTO mentions VALUES(?,?,?,?) ON CONFLICT(channel_id,day,user_id) {up}",
                       [(cid, d, u, n) for (d, u), n in b.mentions.items()])
        db.executemany("INSERT OR REPLACE INTO fame VALUES(?,?,?,?,?,?,?,?,?,?)", b.fame)
    for uid, (name, av) in b.users.items():
        db.execute("INSERT INTO users(id,name,avatar) VALUES(?,?,?) "
                   "ON CONFLICT(id) DO UPDATE SET name=excluded.name, avatar=excluded.avatar", (uid, name, av))


# ---------------------------------------------------------------- terminal dashboard
UTF = "utf" in (getattr(sys.stdout, "encoding", "") or "").lower()
COLOR = sys.stdout.isatty() and not os.environ.get("NO_COLOR")
if os.name == "nt":
    os.system("")  # switches on ANSI escape codes in the Windows console
CODES = dict(bold="1", dim="2", cyan="36", green="32", yellow="33", magenta="35", red="31")
SPIN = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏" if UTF else "|/-\\"
BAR_FULL, BAR_EMPTY = ("█", "░") if UTF else ("#", "-")
TICK, DOT = ("✓", "·") if UTF else ("+", "-")


def fmt_int(n):
    return f"{int(n):,}"


def fmt_dur(s):
    """Seconds -> 03:12 or 1:02:03. None or infinity shows as --:--."""
    if s is None or s != s or s == float("inf"):
        return "--:--"
    h, rem = divmod(int(max(s, 0)), 3600)
    m, sec = divmod(rem, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m:02d}:{sec:02d}"


def bar(frac, width):
    n = round(min(max(frac, 0.0), 1.0) * width)
    return BAR_FULL * n + BAR_EMPTY * (width - n)


def fit(parts, width):
    """Join [(text, style), ...] into one coloured string that is at most `width` characters wide."""
    out, used = [], 0
    for text, style in parts:
        room = width - used
        if room <= 0:
            break
        if len(text) > room:
            text = text[:max(room - 1, 0)] + ("…" if UTF else ">")
        out.append(f"\x1b[{CODES[style]}m{text}\x1b[0m" if COLOR and style else text)
        used += len(text)
    return "".join(out)


class Live:
    """Redraws a block of lines in place at the bottom of the terminal.

    Log lines printed while it is running are written above the block (see print())."""

    def __init__(self, render):
        self.render, self.n, self.task = render, 0, None
        self.lock = threading.RLock()

    def _w(self, s):
        sys.stdout.write(s)
        sys.stdout.flush()

    def _clear(self):
        if self.n:
            self._w(f"\x1b[{self.n}F\x1b[J")  # up n lines, then wipe to the end of the screen
            self.n = 0

    def draw(self):
        with self.lock:
            cols, rows = shutil.get_terminal_size((100, 30))
            frame = [fit(p, cols - 1) for p in self.render(cols, rows)][:max(rows - 2, 3)]
            self._clear()
            self._w("\n".join(frame) + "\n")
            self.n = len(frame)

    def log(self, text):
        with self.lock:
            self._clear()
            self._w(text + "\n")
            self.draw()

    async def _loop(self):
        while True:
            self.draw()
            await asyncio.sleep(0.2)

    def start(self):
        global _live
        self._w("\x1b[?25l")  # hide the cursor
        atexit.register(lambda: sys.stdout.write("\x1b[?25h"))  # never leave it hidden
        _live = self
        self.task = asyncio.get_running_loop().create_task(self._loop())

    def stop(self):
        global _live
        if self.task:
            self.task.cancel()
            self.task = None
        with self.lock:
            self._clear()
            self._w("\x1b[?25h")
        _live = None


class Dash:
    """What a scan is doing right now: drives the live display, and the plain log when there is no terminal."""

    def __init__(self, guild_name, year, workers):
        self.guild, self.year, self.workers = guild_name, year, workers
        self.t0 = time.time()
        self.mode = "setup"  # setup -> crawl
        self.phase, self.sub_text, self.sub_done, self.sub_total = "Starting", "", 0, 0
        self.total = self.done = self.skipped = self.failed = 0
        self.msgs = 0
        self.crawl_t0 = None
        self.running = {}  # worker number -> dict(name, seen, frac, t0, start_ts, end_ts)
        self.recent = deque(maxlen=3)
        self.samples = deque()  # (time, messages so far) for the speed estimate
        self.sizes = []  # message counts of finished channels (for guessing the ones still to come)
        self.biggest = []

    # ---- phases before the crawl
    def set_phase(self, name, total=0):
        self.phase, self.sub_text, self.sub_done, self.sub_total = name, "", 0, total

    def sub(self, done, total, text=""):
        self.sub_done, self.sub_total, self.sub_text = done, total, text

    # ---- the crawl
    def plan(self, total, skipped):
        self.mode, self.phase = "crawl", "Reading messages"
        self.total, self.skipped, self.crawl_t0 = total, skipped, time.time()
        self.samples.clear()
        self.samples.append((self.crawl_t0, 0))

    def begin(self, w, name, start_ts, end_ts):
        self.running[w] = dict(name=name, seen=0, frac=0.0, t0=time.time(), start_ts=start_ts,
                               end_ts=max(end_ts, start_ts + 1))

    def progress(self, w, seen, ts):
        r = self.running.get(w)
        if not r:
            return
        self.msgs += seen - r["seen"]
        r["seen"] = seen
        r["frac"] = min(max((ts - r["start_ts"]) / (r["end_ts"] - r["start_ts"]), 0.0), 1.0)
        now = time.time()
        if now - self.samples[-1][0] >= 0.5:
            self.samples.append((now, self.msgs))
            while len(self.samples) > 2 and now - self.samples[0][0] > 30:
                self.samples.popleft()

    def finish(self, w, ok=True):
        r = self.running.pop(w, None)
        self.done += 1
        if not r:
            return None
        secs = time.time() - r["t0"]
        if ok:
            self.sizes.append(r["seen"])
            self.biggest.append((r["seen"], r["name"], secs))
        else:
            self.failed += 1
        self.recent.appendleft((r["name"], r["seen"], secs, ok))
        return r["seen"], secs

    # ---- estimates
    def rate(self):
        """Messages per second over the last ~30 seconds."""
        if not self.samples:
            return 0.0
        t, m = self.samples[0]
        now = time.time()
        if now - t >= 1.5:
            return max((self.msgs - m) / (now - t), 0.0)
        return 0.0

    def remaining(self):
        """Rough number of messages still to read. Channels are read oldest message first, so how far
        through the year a channel is tells us how big it will be; channels not started use the average."""
        known = [r["seen"] / r["frac"] for r in self.running.values() if r["frac"] >= 0.03]
        avg = (sum(self.sizes) / len(self.sizes)) if self.sizes else (sum(known) / len(known) if known else 2000)
        left = 0.0
        for r in self.running.values():
            est = r["seen"] / r["frac"] if r["frac"] >= 0.03 else avg
            left += max(est - r["seen"], 0)
        pending = max(self.total - self.done - len(self.running), 0)
        return left + pending * avg

    def eta(self):
        rate = self.rate()
        return self.remaining() / rate if rate > 0 else None

    def overall(self):
        rest = self.remaining()
        return self.msgs / (self.msgs + rest) if (self.msgs + rest) else 1.0

    def status_line(self):
        eta = self.eta()
        return (f"{self.done}/{self.total} channels, {fmt_int(self.msgs)} messages, {self.rate():,.0f} msg/s, "
                f"elapsed {fmt_dur(time.time() - self.t0)}, ETA {fmt_dur(eta)}")

    # ---- drawing
    def render(self, cols, rows):
        now = time.time()
        bw = max(10, min(34, cols - 52))
        left = f"Den Debrief  {self.guild} {self.year}"
        right = f"elapsed {fmt_dur(now - self.t0)}"
        lines = [[(left, "bold"), (" " * max(cols - 1 - len(left) - len(right), 2), None), (right, "dim")]]
        if self.mode != "crawl":
            spin = SPIN[int(now * 10) % len(SPIN)]
            line = [(f"{spin} {self.phase}", "bold")]
            if self.sub_total:
                line += [("  ", None), (bar(self.sub_done / self.sub_total, bw), "cyan"),
                         (f"  {self.sub_done}/{self.sub_total}", None)]
            if self.sub_text:
                line.append((f"  {self.sub_text}", "dim"))
            return lines + [line]

        done_ch = self.done + self.skipped
        total_ch = self.total + self.skipped
        frac = self.overall()
        lines.append([("Reading messages  ", "bold"), (bar(frac, bw), "cyan"), (f" {frac * 100:3.0f}%", "bold"),
                      (f"   {done_ch}/{total_ch} channels", None),
                      (f"  ({self.skipped} already up to date)" if self.skipped else "", "dim")])
        eta = self.eta()
        if eta is None:
            tail = [("  ETA working it out...", "yellow")]
        else:
            clock = datetime.fromtimestamp(now + eta).strftime("%H:%M")
            tail = [(f"  ETA {fmt_dur(eta)}", "green"), (f"  (finishing about {clock})", "dim")]
        lines.append([(f"{fmt_int(self.msgs)} messages", "bold"), (f"   {DOT}  {self.rate():,.0f} msg/s", None)] + tail)
        lines.append([])
        room = rows - 10  # keep the whole block shorter than the window
        shown = sorted(self.running.items())[:max(room, 2)]
        lines.append([("Reading now", "dim")])
        for w, r in shown:
            secs = max(now - r["t0"], 0.1)
            left_s = secs * (1 - r["frac"]) / r["frac"] if r["frac"] >= 0.03 else None
            lines.append([(f"  {r['name'][:22]:<22} ", None), (bar(r["frac"], 14), "magenta"),
                          (f" {r['frac'] * 100:3.0f}%", None), (f"  {fmt_int(r['seen']):>9} msgs", None),
                          (f"  {r['seen'] / secs:>6,.0f}/s", "dim"),
                          (f"  ~{fmt_dur(left_s)} left" if left_s is not None else "", "dim")])
        for _ in range(len(shown), min(self.workers, max(room, 2))):
            lines.append([("  idle", "dim")])
        if self.recent and rows > 18:
            lines.append([("Finished", "dim")])
            for name, seen, secs, ok in self.recent:
                lines.append([(f"  {TICK if ok else '!'} ", "green" if ok else "red"),
                              (f"{name[:22]:<22} {fmt_int(seen):>9} msgs  in {fmt_dur(secs)}", None)])
        lines.append([("Ctrl-C is safe: progress is saved as it goes, so just run it again to carry on.", "dim")])
        return lines


# ---------------------------------------------------------------- channel picker
# Categories whose name contains one of these words start out ignored (case-insensitive).
# Change them with --ignore-categories "tickets,staff,admin,entrance".
IGNORE_WORDS = "tickets,staff,admin,entrance"


def off_by_default(category_name, words):
    """True if a category name contains any of the ignore words."""
    n = (category_name or "").lower()
    return any(w and w in n for w in words)


def pick_channels(groups, on, title="Which channels should Den Debrief read?"):
    """Full-screen checklist driven by the arrow keys.

    groups: [(category name, [(channel id, label), ...]), ...]
    on:     {channel id: True (read) or False (ignore)}
    Returns an edited copy of `on`, or None if the person cancelled.
    Raises if the terminal can't run curses (the caller then keeps the defaults).
    """
    import curses

    os.environ.setdefault("ESCDELAY", "25")  # make the Esc key feel instant
    on = dict(on)
    labels = {cid: lab for _, chans in groups for cid, lab in chans}
    rows = []  # (group index, channel id or None for the category row)
    for gi, (_, chans) in enumerate(groups):
        rows.append((gi, None))
        rows.extend((gi, cid) for cid, _ in chans)

    def kids(gi):
        return [cid for cid, _ in groups[gi][1]]

    def set_row(i, val):
        gi, cid = rows[i]
        for k in ([cid] if cid is not None else kids(gi)):
            on[k] = val

    def run(scr):
        try:
            curses.curs_set(0)
        except curses.error:
            pass
        curses.raw()  # Ctrl-C arrives as a key (3) instead of killing the crawl mid-screen
        scr.keypad(True)
        scr.timeout(250)  # wake up regularly so a resized window redraws
        if curses.has_colors():
            curses.start_color()
            curses.use_default_colors()
            curses.init_pair(1, curses.COLOR_GREEN, -1)
            curses.init_pair(2, curses.COLOR_RED, -1)
        pos, top = 0, 0
        h, w = scr.getmaxyx()

        def put(y, text, attr=0):
            if 0 <= y < h:
                try:
                    scr.addnstr(y, 0, text, max(w - 1, 0), attr)
                except curses.error:
                    pass

        while True:
            h, w = scr.getmaxyx()
            room = max(h - 4, 1)  # rows between the 2 header lines and the 2 footer lines
            pos = max(0, min(pos, len(rows) - 1))
            if pos < top:
                top = pos
            if pos >= top + room:
                top = pos - room + 1
            scr.erase()
            put(0, title, curses.A_BOLD)
            put(1, "[x] read   [ ] ignored   [-] some of this category is read")
            for y, i in enumerate(range(top, min(top + room, len(rows)))):
                gi, cid = rows[i]
                if cid is None:
                    ks = kids(gi)
                    n_on = sum(1 for k in ks if on[k])
                    mark = "x" if n_on == len(ks) else " " if n_on == 0 else "-"
                    text = f"[{mark}] {clean_channel(groups[gi][0]).upper()}  ({n_on}/{len(ks)})"
                    attr = curses.A_BOLD
                else:
                    mark = "x" if on[cid] else " "
                    text = f"      [{mark}] {labels[cid]}"
                    attr = curses.color_pair(1 if on[cid] else 2) if curses.has_colors() else 0
                if i == pos:
                    attr |= curses.A_REVERSE
                put(2 + y, text.ljust(max(w - 1, 0)), attr)
            n_read = sum(1 for v in on.values() if v)
            put(h - 2, f"{n_read} of {len(on)} channels will be read, {len(on) - n_read} ignored", curses.A_BOLD)
            put(h - 1, "Up/Down move   Left ignore   Right read   Space toggle   a all   n none   Enter done   q cancel")
            scr.refresh()

            k = scr.getch()
            if k == -1 or k == curses.KEY_RESIZE:
                continue
            if k in (curses.KEY_UP, ord("k")):
                pos -= 1
            elif k in (curses.KEY_DOWN, ord("j")):
                pos += 1
            elif k in (curses.KEY_LEFT, ord("h")):
                set_row(pos, False)
            elif k in (curses.KEY_RIGHT, ord("l")):
                set_row(pos, True)
            elif k == ord(" "):
                gi, cid = rows[pos]
                now_on = on[cid] if cid is not None else all(on[x] for x in kids(gi))
                set_row(pos, not now_on)
            elif k == curses.KEY_PPAGE:
                pos -= room
            elif k == curses.KEY_NPAGE:
                pos += room
            elif k == curses.KEY_HOME:
                pos = 0
            elif k == curses.KEY_END:
                pos = len(rows) - 1
            elif k == ord("a"):
                on.update({c: True for c in on})
            elif k == ord("n"):
                on.update({c: False for c in on})
            elif k in (10, 13, curses.KEY_ENTER):
                return on
            elif k in (ord("q"), 27, 3):  # q, Esc, Ctrl-C
                return None

    return curses.wrapper(run)


async def choose_channels(db, guild, args, chans, threads, humans, vis_cache):
    """Ask which channels to ignore and add them to args.exclude. False = the person cancelled.

    Starting point for each channel: what was chosen last run, otherwise on unless its
    category name contains one of the ignore words. The choice is saved in the database,
    so unattended runs (--no-menu, or no terminal) reuse it without asking again."""
    live = {c.id for c in chans if not skip_reason(guild, c, args, humans, vis_cache)}
    live |= {t.parent_id for t in threads if not skip_reason(guild, t, args, humans, vis_cache)}
    words = tuple(w.strip().lower() for w in args.ignore_categories.split(",") if w.strip())
    seen = set(json.loads(meta_get(db, "menu_seen", "[]")))
    off = set(json.loads(meta_get(db, "menu_off", "[]")))

    groups, on = [], {}
    for cat, members in guild.by_category():  # same order as the server's sidebar
        items = []
        for ch in members:
            if ch.id not in live:
                continue
            if isinstance(ch, discord.ForumChannel):
                tag = "(forum) "
            elif isinstance(ch, (discord.VoiceChannel, discord.StageChannel)):
                tag = "(voice) "
            else:
                tag = "#"
            items.append((ch.id, tag + clean_channel(ch.name)))
            if ch.id in seen:
                on[ch.id] = ch.id not in off
            else:
                on[ch.id] = not off_by_default(cat.name if cat else "", words)
        if items:
            groups.append((cat.name if cat else "(no category)", items))
    if not groups:
        return True

    if not args.no_menu and sys.stdin.isatty() and sys.stdout.isatty():
        try:
            # a thread, so the gateway keeps its heartbeat while the menu waits for you
            result = await asyncio.to_thread(pick_channels, groups, on)
        except Exception as e:  # noqa: BLE001
            print(f"  (channel picker unavailable: {e!r}; using the saved/default choices)", flush=True)
            result = on
        if result is None:
            print("Cancelled. Nothing was crawled and nothing was changed.", flush=True)
            return False
        on = result
    else:
        print("Channel picker skipped (--no-menu or no terminal); using the saved/default choices.", flush=True)

    ignored = {cid for cid, v in on.items() if not v}
    meta_set(db, "menu_seen", json.dumps(sorted(seen | set(on))))
    meta_set(db, "menu_off", json.dumps(sorted((off - set(on)) | ignored)))
    db.commit()
    args.exclude |= ignored

    parts = []
    for cname, items in groups:
        gone = [lab for cid, lab in items if cid in ignored]
        if gone and len(gone) == len(items):
            parts.append(f"{clean_channel(cname)} (whole category)")
        else:
            parts.extend(gone)
    print(f"Reading {len(on) - len(ignored)} channels, ignoring {len(ignored)}"
          + (": " + ", ".join(parts[:40]) + (" ..." if len(parts) > 40 else "") if parts else ""), flush=True)
    return True


# ---------------------------------------------------------------- crawling
def skip_reason(guild, c, args, humans, vis_cache):
    """Why a channel/thread should not be crawled (None = crawl it).

    "Private" means hidden from most real members, not just from @everyone, because
    many servers hide everything behind a member role."""
    is_thread = isinstance(c, discord.Thread)
    parent = c.parent if is_thread else c
    if parent is None:
        return "no parent"
    if c.id in args.exclude or parent.id in args.exclude:
        return "excluded"
    if not args.include_private:
        if is_thread and c.type == discord.ChannelType.private_thread:
            return "private thread"
        if getattr(parent, "nsfw", False):
            return "age-restricted"
        if parent.id not in vis_cache:
            if len(humans) >= 5:
                vis_cache[parent.id] = sum(1 for m in humans if parent.permissions_for(m).view_channel) / len(humans)
            else:  # member list unavailable: fall back to @everyone
                vis_cache[parent.id] = 1.0 if parent.permissions_for(guild.default_role).view_channel else 0.0
        if vis_cache[parent.id] < args.public_threshold:
            return "restricted"
    me = parent.permissions_for(guild.me)
    if not (me.view_channel and me.read_message_history):
        return "bot has no access"
    return None


async def scan_archived(p, threads, year_start):
    # Discord lists archived threads newest-archived first. A thread archived before the year
    # began can't have messages from this year, so everything after that point can be skipped.
    async for t in p.archived_threads(limit=None):
        if t.archive_timestamp and t.archive_timestamp < year_start:
            break
        threads[t.id] = t


async def gather_channels(guild, year_start, dash, parallel=5):
    parents = [*guild.text_channels, *guild.voice_channels, *guild.stage_channels, *guild.forums]
    threads = {t.id: t for t in guild.threads}
    scan = [*guild.text_channels, *guild.forums]
    sem, done = asyncio.Semaphore(parallel), 0
    dash.sub(0, len(scan))

    async def one(p):
        nonlocal done
        async with sem:
            try:
                await asyncio.wait_for(scan_archived(p, threads, year_start), timeout=90)
            except asyncio.TimeoutError:
                print(f"  archived threads of #{p.name} took over 90s, moving on", flush=True)
            except (discord.Forbidden, discord.HTTPException):
                pass
            done += 1
            dash.sub(done, len(scan), f"#{p.name}")

    await asyncio.gather(*(one(p) for p in scan))
    # forums themselves have no messages; their posts are threads
    return [p for p in parents if not isinstance(p, discord.ForumChannel)], list(threads.values())


async def scan_firsts(db, todo, year_start, workers, year, say):
    """Find each member's earliest message ever (before the debrief year), for the "Den age" slide.

    The main crawl only reads from 1 January of the debrief year, so on its own it can't tell that
    someone has been posting since 2024. This reads every readable channel from its very beginning
    up to that date and keeps the earliest time seen per author. Only a timestamp is stored, never
    any text. It can take a while on a big server, but it is resumable (finished channels are
    remembered) and a channel is only ever scanned once per year.
    """
    key = f"firsts_done:{year}"
    done = set(json.loads(meta_get(db, key) or "[]"))
    left = [c for c in todo if c.id not in done]
    if not left:
        return
    say(f"Looking for everyone's earliest message in {len(left)} channels (one-off, safe to stop)...")
    queue = asyncio.Queue()
    for c in left:
        queue.put_nowait(c)
    before = discord.Object(discord.utils.time_snowflake(year_start))
    finished = 0

    async def one(c):
        found = {}
        try:
            async for m in c.history(limit=None, before=before, oldest_first=True):
                if countable(m) and m.author.id not in found:
                    found[m.author.id] = int(m.created_at.timestamp())
        except discord.Forbidden:
            pass  # no access: nothing to learn here
        for uid, ts in found.items():
            db.execute("INSERT INTO firsts(user_id,ts) VALUES(?,?) "
                       "ON CONFLICT(user_id) DO UPDATE SET ts=MIN(ts, excluded.ts)", (uid, ts))
        done.add(c.id)
        meta_set(db, key, json.dumps(sorted(done)))
        db.commit()  # progress and data together, so a stopped run resumes cleanly

    async def worker():
        nonlocal finished
        while True:
            try:
                c = queue.get_nowait()
            except asyncio.QueueEmpty:
                return
            try:
                await one(c)
            except Exception as e:  # noqa: BLE001  one bad channel retries next run, it doesn't sink this one
                say(f"  #{c.name}: earliest-message scan failed ({e!r}); it will retry next run")
            finished += 1
            if finished % 25 == 0:
                say(f"  earliest-message scan: {finished}/{len(left)} channels")

    await asyncio.gather(*(worker() for _ in range(max(1, workers))))


async def crawl(client, guild, args, db, tz):
    year_start = datetime(args.year, 1, 1, tzinfo=tz).astimezone(timezone.utc)
    year_end = datetime(args.year + 1, 1, 1, tzinfo=tz).astimezone(timezone.utc)
    now = datetime.now(timezone.utc)
    rescan_from = (now - timedelta(days=args.rescan_days)).replace(hour=0, minute=0, second=0, microsecond=0)

    dash = Dash(guild.name, args.year, args.workers)
    live = Live(dash.render) if (sys.stdout.isatty() and not args.no_ui) else None
    if live:
        live.start()
    try:
        return await crawl_inner(guild, args, db, year_start, year_end, now, rescan_from, dash, live)
    finally:
        if live:
            live.stop()


async def crawl_inner(guild, args, db, year_start, year_end, now, rescan_from, dash, live):
    dash.set_phase("Loading members")
    print("Loading members...", flush=True)
    if not guild.chunked:  # the gateway usually has them all by now; only ask again if it didn't
        try:
            await asyncio.wait_for(guild.chunk(), timeout=180)
        except Exception as e:  # noqa: BLE001
            print(f"  member load incomplete: {e!r} (using the {len(guild.members)} members already known)", flush=True)
    if guild.chunked or len(guild.members) >= (guild.member_count or float("inf")):
        save_members(db, guild)
    else:
        print("  keeping the previously saved member list: this one is incomplete", flush=True)
    humans = [m for m in guild.members if not m.bot][:1500]
    vis_cache = {}

    dash.set_phase("Finding channels and threads")
    print("Finding channels and threads...", flush=True)
    chans, threads = await gather_channels(guild, year_start, dash)
    if live:
        live.stop()  # the picker needs the whole terminal to itself
    if not await choose_channels(db, guild, args, chans, threads, humans, vis_cache):
        return False
    if live:
        live.start()
    todo, hidden = [], []
    for c in [*chans, *threads]:
        reason = skip_reason(guild, c, args, humans, vis_cache)
        if reason in ("restricted", "age-restricted", "private thread") and not isinstance(c, discord.Thread):
            hidden.append(c.name)
        parent_id = c.parent_id if isinstance(c, discord.Thread) else None
        db.execute("INSERT INTO channels(id,name,parent_id,skip,reason) VALUES(?,?,?,?,?) "
                   "ON CONFLICT(id) DO UPDATE SET name=excluded.name, parent_id=excluded.parent_id, "
                   "skip=excluded.skip, reason=excluded.reason",
                   (c.id, c.name, parent_id, 1 if reason else 0, reason))
        if reason:
            purge_channel(db, c.id)  # became private/excluded: forget it
        else:
            todo.append(c)
    db.commit()
    skipped = Counter(r[0] for r in db.execute("SELECT reason FROM channels WHERE skip=1"))
    if skipped:
        print("Skipped: " + ", ".join(f"{n} {r}" for r, n in skipped.items()), flush=True)
    if hidden:
        print(f"Left out because most members can't see them ({len(hidden)}): " + ", ".join(hidden[:40])
              + (" ..." if len(hidden) > 40 else ""), flush=True)
        print("  (wrong call? --public-threshold 0.2 lets in channels seen by fewer people; "
              "--include-private reads everything)", flush=True)

    keep_text = not args.no_quotes

    # ---- plan: work out which channels really need reading
    # Discord tells us each channel's newest message id up front, so a channel with nothing from this
    # year, or nothing new since last run (and nothing recent enough to re-scan), costs no requests at all.
    jobs, up_to_date, catch_up, catch_up_failed = [], 0, set(), []
    for c in todo:
        row = db.execute("SELECT last_id, extra_done FROM channels WHERE id=?", (c.id,)).fetchone()
        last_id = row[0] if row else 0
        if last_id and not row[1]:
            catch_up.add(c.id)  # read by an older version: never skip until the extra data is filled in
        lm = getattr(c, "last_message_id", None)
        if lm:
            lm_time = discord.utils.snowflake_time(lm)
            if lm_time < year_start or (c.id not in catch_up and last_id and lm <= last_id and lm_time < rescan_from):
                up_to_date += 1
                continue
        jobs.append((c, last_id))
    jobs.sort(key=lambda j: isinstance(j[0], discord.Thread))  # big channels first, threads last
    dash.plan(len(jobs), up_to_date)
    print(f"Reading {len(jobs)} channels with {args.workers} at a time "
          f"({up_to_date} skipped: nothing new since last run).", flush=True)

    queue = asyncio.Queue()
    for j in jobs:
        queue.put_nowait(j)
    errors = []
    if catch_up:
        print(f"One-off catch-up: re-reading {len(catch_up)} channels for reply and word-by-day data. "
              "This takes about as long as a first run; stopping is safe.", flush=True)

    async def fill_extra(w, c, last_id):
        """Add reply targets and hourly words to messages stored by an older version. Nothing else changes."""
        done_to = db.execute("SELECT extra_last FROM channels WHERE id=?", (c.id,)).fetchone()[0] or 0
        after = max(done_to, discord.utils.time_snowflake(year_start) - 1)
        words, rows, seen, newest = Counter(), [], 0, after

        def save():
            for mid, ref, uid, author, hour, text in rows:
                if db.execute("UPDATE messages SET reply_msg=?, reply_uid=? WHERE id=?", (ref, uid, mid)).rowcount:
                    for t in words_of(text):
                        words[(c.id, hour, author, t)] += 1
            db.executemany("INSERT INTO hwords VALUES(?,?,?,?,?) ON CONFLICT(channel_id,day,user_id,word) "
                           "DO UPDATE SET n=n+excluded.n", [(*k, n) for k, n in words.items()])
            db.execute("UPDATE channels SET extra_last=? WHERE id=?", (newest, c.id))
            db.commit()  # progress and data together, so a resumed run never counts anything twice
            rows.clear()
            words.clear()

        dash.begin(w, clean_channel(c.name), year_start.timestamp(), min(now, year_end).timestamp())
        async for m in c.history(limit=None, after=discord.Object(after), before=discord.Object(last_id + 1),
                                 oldest_first=True):
            newest = m.id
            seen += 1
            if seen % 50 == 0:
                dash.progress(w, seen, m.created_at.timestamp())
            if countable(m):
                rows.append((m.id, *reply_target(m), m.author.id, m.created_at.strftime("%Y-%m-%dT%H"),
                             m.content or ""))
            if len(rows) >= CHECKPOINT:
                save()
        save()
        db.execute("UPDATE channels SET extra_done=1 WHERE id=?", (c.id,))
        db.commit()
        dash.finish(w)
        dash.done -= 1  # the normal read that follows is what counts this channel as done

    async def read_channel(w, c, last_id):
        if c.id in catch_up:
            try:
                await fill_extra(w, c, last_id)
            except discord.Forbidden:
                pass  # the normal read below records the lost access
            except Exception:
                catch_up_failed.append(c.name)
                raise
        elif not last_id:
            db.execute("UPDATE channels SET extra_done=1 WHERE id=?", (c.id,))  # a fresh read has everything
        start = year_start
        if last_id:
            last_dt = discord.utils.snowflake_time(last_id).replace(hour=0, minute=0, second=0, microsecond=0)
            start = max(year_start, min(rescan_from, last_dt))
        if start >= year_end or start > now:
            dash.done += 1
            return
        from_day = start.strftime("%Y-%m-%d")
        purge_channel(db, c.id, from_day if last_id else None)
        prev = db.execute("SELECT MAX(ts) FROM messages WHERE channel_id=? AND ts<?",
                          (c.id, int(start.timestamp()))).fetchone()[0]
        state = {c.id: prev}
        b, newest, seen = Batch(), last_id, 0
        kw = dict(limit=None, after=discord.Object(discord.utils.time_snowflake(start) - 1), oldest_first=True)
        if year_end < now:
            kw["before"] = discord.Object(discord.utils.time_snowflake(year_end))
        dash.begin(w, clean_channel(c.name), start.timestamp(), min(now, year_end).timestamp())
        try:
            async for m in c.history(**kw):
                ingest(m, b, guild, state, keep_text)
                newest = max(newest, m.id)
                seen += 1
                if seen % 50 == 0:
                    dash.progress(w, seen, m.created_at.timestamp())
                if len(b.msgs) >= CHECKPOINT:
                    # save as we go: if the run is stopped, the next one resumes from here
                    flush(db, b)
                    db.execute("UPDATE channels SET last_id=? WHERE id=?", (newest, c.id))
                    db.commit()
                    b = Batch()
        except discord.Forbidden:
            db.execute("UPDATE channels SET skip=1, reason='bot has no access' WHERE id=?", (c.id,))
            purge_channel(db, c.id)
            db.commit()
            dash.finish(w, ok=False)
            print(f"#{c.name}: no access, skipped", flush=True)
            return
        dash.progress(w, seen, min(now, year_end).timestamp())
        if b.msgs:
            flush(db, b)
        db.execute("UPDATE channels SET last_id=? WHERE id=?", (newest, c.id))
        db.commit()
        n, secs = dash.finish(w)
        # in the live display the panel shows everything; only log the notable ones. Plain logs get all.
        if not live or n >= 2000 or secs >= 10:
            print(f"[{dash.done}/{dash.total}] #{c.name}: {fmt_int(n)} messages in {fmt_dur(secs)}", flush=True)

    async def worker(w):
        while True:
            try:
                c, last_id = queue.get_nowait()
            except asyncio.QueueEmpty:
                return
            try:
                await read_channel(w, c, last_id)
            except Exception as e:  # noqa: BLE001  one bad channel shouldn't sink the run; it retries next time
                dash.finish(w, ok=False)
                errors.append(c.name)
                print(f"#{c.name}: failed ({e!r}); it will be retried next run", flush=True)

    async def heartbeat():  # no terminal to draw on (cron, a pipe): a status line every 30 seconds
        while True:
            await asyncio.sleep(30)
            print("Progress: " + dash.status_line(), flush=True)

    beat = None if live else asyncio.create_task(heartbeat())
    try:
        await asyncio.gather(*(worker(w) for w in range(args.workers)))
    finally:
        if beat:
            beat.cancel()
    if live:
        live.stop()
    took = time.time() - (dash.crawl_t0 or dash.t0)
    print(f"Read {len(jobs) - len(errors)} channels ({up_to_date} already up to date"
          + (f", {len(errors)} failed" if errors else "") + f"): {fmt_int(dash.msgs)} messages in {fmt_dur(took)}"
          + (f", about {dash.msgs / took:,.0f} msg/s" if took > 1 and dash.msgs else ""), flush=True)
    if dash.biggest:
        top = sorted(dash.biggest, reverse=True)[:5]
        print("Biggest: " + ", ".join(f"#{n} {fmt_int(s)} ({fmt_dur(t)})" for s, n, t in top), flush=True)

    if not args.no_first_scan:  # everyone's earliest message ever, for the "Den age" slide
        try:
            await scan_firsts(db, todo, year_start, args.workers, args.year, lambda m: print(m, flush=True))
        except Exception as e:  # noqa: BLE001  extras must never sink the run
            print(f"Earliest-message scan skipped: {e!r}", flush=True)

    if botlogs and not args.no_botlogs:  # the bot's own log channels: level-ups, edits, joins and leaves (counts only)
        try:
            await botlogs.crawl_botlogs(guild, db, year_start, say=lambda m: print(m, flush=True))
        except Exception as e:  # noqa: BLE001  extras must never sink the run
            print(f"Bot logs skipped: {e!r}", flush=True)

    if not catch_up_failed:
        meta_set(db, "extra_ready", 1)
    meta_set(db, "guild", guild.id)
    meta_set(db, "name", guild.name)
    meta_set(db, "year", args.year)
    meta_set(db, "icon_url", str(guild.icon.replace(size=512, static_format="png").url) if guild.icon else "")
    meta_set(db, "last_run", datetime.now(timezone.utc).isoformat(timespec="seconds"))
    db.commit()
    return True


# ---------------------------------------------------------------- assets (avatars, icon, hall-of-fame pictures)

EMOJI_URL_RE = re.compile(r"/emojis/(\d+)\.(png|gif|webp)", re.I)


def sync_emoji_map(db, guild_emojis=None):
    """Work out which custom emoji id belongs to each ':name:' key.
    Sources: ids inside stored CDN urls (old rows too), then the server's own emoji list for any gaps."""
    known = {r[0]: r for r in db.execute("SELECT key,eid,animated,file FROM emoji_map")}
    for tbl in ("emoji", "react_emoji"):
        for key, url in db.execute(f"SELECT key, MAX(url) FROM {tbl} WHERE url IS NOT NULL GROUP BY key"):
            m = EMOJI_URL_RE.search(url or "")
            if m and (key not in known or not known[key][1]):
                db.execute("INSERT INTO emoji_map(key,eid,animated,file) VALUES(?,?,?,NULL) "
                           "ON CONFLICT(key) DO UPDATE SET eid=excluded.eid, animated=excluded.animated",
                           (key, int(m.group(1)), 1 if m.group(2).lower() == "gif" else 0))
                known[key] = (key, int(m.group(1)), 0, None)
    # keys used before urls were stored: match by name against the server's own emoji
    for key, eid, animated in (guild_emojis or []):
        if key not in known or not known[key][1]:
            db.execute("INSERT INTO emoji_map(key,eid,animated,file) VALUES(?,?,?,NULL) "
                       "ON CONFLICT(key) DO UPDATE SET eid=excluded.eid, animated=excluded.animated",
                       (key, eid, 1 if animated else 0))
            known[key] = (key, eid, animated, None)
    db.commit()


def needed_emoji_keys(db, top=12):
    """Custom emoji that pages can show: top server emoji, top reactions, and everyone's favourite."""
    keys = []
    for tbl in ("emoji", "react_emoji"):
        keys += [r[0] for r in db.execute(f"SELECT key FROM {tbl} WHERE key LIKE ':%:' GROUP BY key ORDER BY SUM(n) DESC LIMIT ?", (top,))]
    best = {}
    for uid, key, n in db.execute("SELECT user_id,key,SUM(n) FROM emoji WHERE key LIKE ':%:' GROUP BY user_id,key"):
        if uid not in best or (n, key) > best[uid]:
            best[uid] = (n, key)
    keys += [k for _, k in best.values()]
    return list(dict.fromkeys(keys))


def fetch_emoji_assets(db, out, guild_emojis=None):
    sync_emoji_map(db, guild_emojis)
    for key in needed_emoji_keys(db):
        row = db.execute("SELECT eid,animated,file FROM emoji_map WHERE key=?", (key,)).fetchone()
        if not row or not row[0]:
            print(f"  (no id found for emoji {key}; showing its name)", flush=True)
            continue
        eid, animated, f = row
        if f and (out / f).exists():
            continue
        p = out / "assets" / "emoji" / f"{eid}.{'gif' if animated else 'png'}"
        url = custom_emoji_url(eid, animated)
        if not p.exists() and not download(url, p) and not animated:
            continue
        if not p.exists() and animated:  # animated flag can be wrong for old rows: try the other format once
            alt = out / "assets" / "emoji" / f"{eid}.png"
            if download(custom_emoji_url(eid, False), alt):
                p = alt
        if p.exists():
            db.execute("UPDATE emoji_map SET file=? WHERE key=?", (f"assets/emoji/{p.name}", key))
    db.commit()


def emoji_ref_factory(db, out):
    """key,url -> best src for an <img>: downloaded file, else CDN link, else None (page shows the name)."""
    m = {r[0]: r for r in db.execute("SELECT key,eid,animated,file FROM emoji_map")}

    def ref(key, url=None):
        r = m.get(key)
        if r:
            if r[3] and (out / r[3]).exists():
                return r[3]
            if r[1]:
                return custom_emoji_url(r[1], r[2])
        return url or None
    return ref

def fetch_assets(db, out, args, guild_emojis=None):
    assets = out / "assets"
    fetch_emoji_assets(db, out, guild_emojis)
    # server icon
    icon_url = meta_get(db, "icon_url")
    if icon_url:
        p = assets / f"icon.{ext_of(icon_url)}"
        if not p.exists():
            download(icon_url, p)
        if p.exists():
            meta_set(db, "icon_file", f"assets/{p.name}")
            pal = palette(p)
            if pal:
                meta_set(db, "icon_pal", json.dumps(pal))
    # avatars for everyone who gets a trading card
    members, present = load_members(db)
    authors = {r[0] for r in db.execute("SELECT DISTINCT author_id FROM messages")}
    rows = [r for r in db.execute("SELECT id,avatar,avatar_src,avatar_file FROM users")
            if present(r[0]) and (r[0] in authors or str(r[0]) in (members or {}))]
    for uid, av, src, f in rows:
        if not av:
            continue
        if src == av and f and (out / f).exists():
            continue
        p = assets / "av" / f"{uid}.{ext_of(av)}"
        if download(av, p):
            pal = palette(p)
            db.execute("UPDATE users SET avatar_src=?, avatar_file=?, pal=? WHERE id=?",
                       (av, f"assets/av/{p.name}", json.dumps(pal) if pal else None, uid))
    # pictures for the best few hall-of-fame messages (CDN links expire, so save them now)
    for fid, _, _, _, kind, f, src in top_fame(db, present, 8):
        if not src or (f and (out / f).exists()):
            continue
        p = assets / "fame" / f"{fid}.{ext_of(src, 'jpg')}"
        if download(src, p):
            db.execute("UPDATE fame SET media=? WHERE id=?", (f"assets/fame/{p.name}", fid))
    db.commit()


# ---------------------------------------------------------------- who is still here
DELETED_RE = re.compile(r"^deleted[ _]user", re.I)


def save_members(db, guild):
    """Remember who is in the server right now. Only ever called with a complete member list."""
    members = {}
    for m in guild.members:
        if m.bot:
            continue
        members[str(m.id)] = int(m.joined_at.timestamp()) if m.joined_at else 0
        db.execute("INSERT INTO users(id,name,avatar) VALUES(?,?,?) "
                   "ON CONFLICT(id) DO UPDATE SET name=excluded.name, avatar=excluded.avatar",
                   (m.id, m.display_name, str(m.display_avatar.replace(size=128, static_format="png").url)))
    meta_set(db, "members", json.dumps(members))
    db.commit()


def load_members(db):
    """(members, present). members is {str(id): joined timestamp}, or None if never saved.
    present(uid) says whether someone may be named: still in the server and not a deleted account."""
    raw = meta_get(db, "members")
    members = json.loads(raw) if raw else None
    deleted = {r[0] for r in db.execute("SELECT id,name FROM users") if DELETED_RE.match(r[1] or "")}

    def present(uid):
        return uid not in deleted and (members is None or str(uid) in members)

    return members, present


def top_fame(db, present, limit, where="", args=(), skip=frozenset()):
    """The most-reacted messages by people who are still here. `skip` = channel ids never quoted (sensitive ones)."""
    rows = db.execute(f"SELECT id,author_id,n,text,kind,media,media_src,channel_id FROM fame {where} ORDER BY n DESC", args)
    return [r[:7] for r in rows if present(r[1]) and r[7] not in skip][:limit]


# ---------------------------------------------------------------- stats
AWARDS = [
    # key, icon, metric(user) -> number. Title, stat line and tease are in den_debrief_strings.json
    ("chatter", "💬", lambda u: u["msgs"]),
    ("night", "🦉", lambda u: u["night"]),
    ("early", "🌞", lambda u: u["early"]),
    ("essay", "📜", lambda u: round(u["avgw"], 1)),
    ("emoji", "🤩", lambda u: u["emoji"]),
    ("hype", "⭐", lambda u: u["reacts"]),
    ("starter", "🎤", lambda u: u["starters"]),
    ("reply", "↩️", lambda u: u["replies"]),
    ("gifs", "🎞️", lambda u: u["gifs"]),
    ("shutter", "📸", lambda u: u["files"]),
    ("main", "🔥", lambda u: u["mentioned"]),
]
SHOW_ORDER = ["night", "reply", "starter", "emoji", "essay", "hype", "early", "shutter", "gifs", "main", "chatter"]


def persona(u, rank, n):
    m = max(u["msgs"], 1)
    late = pct(u["night"] + u["early"], m)
    if late >= 40 and pct(u["night"], m) >= 25:
        return "foghorn"
    if u["wpm"] >= 12:
        return "novelist"
    if pct(u["replies"], m) >= 40:
        return "replyguy"
    if u["emoji"] / m >= 0.5:
        return "emoji"
    if pct(u["links"] + u["files"], m) >= 15:
        return "linkgoblin"
    if u["reacts"] / m >= 0.5:
        return "crowd"
    # more ways to be a type, so that not every second person gets the same title
    if u.get("gifs", 0) / m >= 0.08:
        return "gifgoblin"
    if pct(u.get("starters", 0), m) >= 12:
        return "icebreaker"
    if u.get("files", 0) / m >= 0.08:
        return "paparazzo"
    if pct(u["early"], m) >= 25:
        return "sunrise"
    if u.get("mentioned", 0) / m >= 0.3:
        return "maincharacter"
    if len(u.get("chans", ())) >= 10:
        return "wanderer"
    if 8 <= u["wpm"] < 12:
        return "storyteller"
    if pct(u["replies"], m) >= 25:
        return "glue"
    if u["short"] >= 70:
        return "oneliner"
    if rank <= max(3, n // 10):
        return ("regular", "pillar")[u["msgs"] % 2]
    if u["msgs"] < 500:
        return ("lurker", "shadow")[u["msgs"] % 2]
    return ("steady", "anchor", "hum")[u["msgs"] % 3]


def load_presence(args, year, names, msgs, only, eligible=None):
    """Presence and games payloads from the bot's analytics.db, or None when unavailable.

    names: {str(user_id): (name, avatar)} for the people allowed to be named; msgs: {str(user_id): count}.
    Everything is optional: a missing module or database, or one from another year, just drops the slides.
    """
    if args.no_presence:
        return None
    if build_presence is None:
        print("Presence slides skipped: den_debrief_snapshot.py / presence_metrics.py not found next to this script.")
        return None
    try:
        analytics_db = create_analytics_snapshot()
    except FileNotFoundError as e:
        print(f"Presence slides skipped: {e}")
        return None
    except Exception as e:  # a flaky network drive must never stop the main debrief
        print(f"Presence slides skipped: could not read the analytics database ({e}).")
        return None
    try:
        res = build_presence(str(analytics_db), names=names, msgs=msgs, optout=args.presence_optout, only=only,
                             eligible=eligible)
    except Exception as e:
        print(f"Presence slides skipped: could not build them ({e}).")
        return None
    finally:
        cleanup_analytics_snapshot(analytics_db)
    if str(res["server"]["pres"]["since"])[:4] != str(year):
        print(f"Presence slides skipped: the analytics database starts in {res['server']['pres']['since'][:4]}, not {year}.")
        return None
    pr = res["server"]["pres"]
    print(f"Presence: {pr['around']:,} estimated member-hours from {pr['since']} to {pr['upto']}, "
          f"{res['server']['games']['distinct']} games spotted.")
    # page data is public to every member: keep raw ids out of it, like the duo list does
    for key in ("residents", "awards"):
        pr[key] = [{k: v for k, v in x.items() if k != "id"} for x in pr[key]]
    gm = res["server"]["games"]
    gm["solo"] = [{k: v for k, v in x.items() if k not in ("pid",)} for x in gm["solo"]]
    return res


def year_for_bins(db, args):
    return int(meta_get(db, "year", args.year))


def compute(db, args):
    """Turn the database into the data the template draws. Returns (server_dict, {user_id: user_dict})."""
    tz = ZoneInfo(args.tz)  # the server's own clock: year boundaries, calendar days, "today"
    # Each person's own clock, for hour-of-day and weekday. Server-wide hour charts count every message at
    # its sender's local hour. Without a sheet (or for anyone not in it) this is just the server timezone.
    tz_db = getattr(args, "tz_db", None) or (str(HERE / "../../data/bot.db") if (HERE / "../../data/bot.db").exists() else ("data/bot.db" if Path("data/bot.db").exists() else None))
    resolver = TzResolver(tz, args.tz_file, args.tz_min_confidence, db_path=tz_db) if TzResolver else None
    if resolver and (args.tz_file or tz_db):
        src = []
        if tz_db: src.append(f"db {tz_db}")
        if args.tz_file: src.append(str(args.tz_file))
        print(f"Timezones: {resolver.summary()} from {', '.join(src)}; everyone else uses {args.tz}.")
        for uid, name, text in resolver.problems:
            print(f"  could not read the timezone for {uid} ({name}): {text!r}; using {args.tz}")
    user_tz = {}
    # Raw activity in UTC, so a page can redraw the clock in whatever timezone the viewer is in.
    # Half-hour slots counted from just before the year starts, so zones with :30 offsets stay right.
    ubase = int(datetime(year_for_bins(db, args), 1, 1, tzinfo=timezone.utc).timestamp()) - 86400
    week_bins = Counter()  # (week * 48 + half-hour of day) -> messages, for the server-wide "when are we around"

    def tz_of(uid):
        z = user_tz.get(uid)
        if z is None:
            z = user_tz[uid] = resolver.for_user(uid) if resolver else tz
        return z

    year = int(meta_get(db, "year", args.year))
    start = int(datetime(year, 1, 1, tzinfo=tz).timestamp())
    end = int(datetime(year + 1, 1, 1, tzinfo=tz).timestamp())
    today = datetime.now(tz).date()
    last_day = min(today, date(year, 12, 31))
    span = (last_day - date(year, 1, 1)).days + 1

    users = {r[0]: dict(name=r[1], avatar=r[2], file=r[3], pal=r[4], token=r[5])
             for r in db.execute("SELECT id,name,avatar,avatar_file,pal,token FROM users")}
    chname = {}
    for cid, name, parent in db.execute("SELECT id,name,parent_id FROM channels"):
        chname[cid] = (name, parent)

    def chan_label(cid):
        name, parent = chname.get(cid, ("?", None))
        if parent and parent in chname:
            name = chname[parent][0]
        return clean_channel(name)

    # Sensitive (venting etc.) channels: their messages count for every number, but they are never named as
    # someone's channel, never quoted, and words typed there never become a member's own word. See den_review.py.
    REV = den_review.load(args, args.db)
    sens_ids = REV.sensitive_ids([(cid, n, par) for cid, (n, par) in chname.items()])
    sens_labels = {chan_label(c) for c in sens_ids}
    if sens_ids:
        print("Sensitive channels (never shown as a top channel; no personal words from them): "
              + ", ".join(sorted(sens_labels)) + ".")
    db.execute("CREATE TEMP TABLE IF NOT EXISTS _sens(id INTEGER PRIMARY KEY)")
    db.execute("DELETE FROM _sens")
    db.executemany("INSERT INTO _sens VALUES(?)", [(i,) for i in sens_ids])
    NS = "channel_id NOT IN (SELECT id FROM _sens)"  # SQL: leave sensitive channels out of personal word stats

    def pub(counter):
        """A channel-name counter without the sensitive channels (for anything that names a channel)."""
        return Counter({c: n for c, n in counter.items() if c not in sens_labels})

    def chan_label_pub(cid):
        return chan_label(-1) if cid in sens_ids else chan_label(cid)

    def avatar_of(uid):
        u = users.get(uid) or {}
        f = u.get("file")
        return f if f and (args.out / f).exists() else (u.get("avatar") or "")

    emoji_ref = emoji_ref_factory(db, args.out)

    def name_of(uid):
        return clean_name((users.get(uid) or {}).get("name"))

    _d_first = date(year, 1, 1).toordinal()
    _d_last = _d_first + span - 1
    P = defaultdict(lambda: dict(msgs=0, days=set(), night=0, early=0, wl=[0] * 6, wsum=0, wcnt=0, reacts=0,
                                 replies=0, files=0, links=0, gifs=0, emoji=0, starters=0,
                                 hours=[0] * 24, first={}, chans=Counter(), uh=Counter()))
    stamps = []  # (timestamp, author) for the longest silence
    hours, wdays = [0] * 24, [0] * 7
    daycount, monthcount, chcount = Counter(), Counter(), Counter()
    wl_all = [0] * 6
    total = files = reacts = wordtotal = wsum = wcnt = 0
    for (cid, uid, ts, w, rc, rp, fl, ln, gf, em, st) in db.execute(
            "SELECT channel_id,author_id,ts,words,reacts,reply,file,links,gifs,emoji,starter FROM messages "
            "WHERE ts>=? AND ts<?", (start, end)):
        lt = datetime.fromtimestamp(ts, tz_of(uid))  # the sender's local time
        h = lt.hour
        p = P[uid]
        total += 1
        p["msgs"] += 1
        o = lt.toordinal()
        o = min(max(o, _d_first), _d_last)  # a member behind the server's timezone sees 1 Jan as 31 Dec: keep it in the year
        p["days"].add(o)
        p["hours"][h] += 1
        p["chans"][chan_label(cid)] += 1
        minute = (h * 60 + lt.minute - DAY_STARTS) % 1440  # minutes since 5am
        od = o - 1 if h * 60 + lt.minute < DAY_STARTS else o
        p["first"][od] = min(minute, p["first"].get(od, minute))
        stamps.append((ts, uid))
        slot = (ts - ubase) // 1800
        p["uh"][slot] += 1
        week_bins[(slot // 48 // 7) * 48 + slot % 48] += 1
        if h < 5:
            p["night"] += 1
        elif h < 9:
            p["early"] += 1
        if w >= 1:
            b = wbucket(w)
            p["wl"][b] += 1
            wl_all[b] += 1
            p["wsum"] += w
            p["wcnt"] += 1
            wsum += w
            wcnt += 1
        wordtotal += w
        p["reacts"] += rc
        p["replies"] += rp
        p["files"] += fl
        p["links"] += ln
        p["gifs"] += gf
        p["emoji"] += em
        p["starters"] += st
        reacts += rc
        files += fl
        hours[h] += 1
        wdays[lt.weekday()] += 1
        sl = lt if tz_of(uid) is tz else datetime.fromtimestamp(ts, tz)  # server calendar for days and months
        daycount[sl.toordinal()] += 1
        monthcount[sl.month] += 1
        chcount[chan_label(cid)] += 1

    mentioned = Counter()
    for uid, n in db.execute("SELECT user_id, SUM(n) FROM mentions GROUP BY user_id"):
        mentioned[uid] = n

    # per-user derived numbers. Everyone counts towards the server totals; only people still here
    # (`ids`, plus `quiet` for members who never posted) are ever named, ranked or given a page.
    members, present = load_members(db)
    if members is None:
        print("No member list saved yet: people who left can still be named, and members who never posted are "
              "missing. Run once without --render-only to fix that.")
    ids = sorted((i for i in P if present(i)), key=lambda i: -P[i]["msgs"])
    quiet = sorted((int(i) for i, joined in (members or {}).items()
                    if int(i) not in P and joined < end and present(int(i))), key=lambda i: name_of(i).lower())
    all_ids = ids + quiet  # trading card order
    rank = {uid: i + 1 for i, uid in enumerate(ids)}
    n_chat = len(ids)
    mean_msgs = sum(P[i]["msgs"] for i in ids) / n_chat if ids else 1
    for uid, p in P.items():
        p["avgw"] = p["wsum"] / p["wcnt"] if p["wcnt"] else 0
        p["wpm"] = round(p["avgw"], 1)
        p["mentioned"] = mentioned[uid]
        wl = sum(p["wl"]) or 1
        p["short"] = pct(p["wl"][0] + p["wl"][1], wl)

    # signature words: lift over the server, so "twt" beats "the"
    # (words typed in sensitive channels are left out of both sides, so a member's share can never be skewed by them)
    srv_words = dict(db.execute(f"SELECT word, SUM(n) FROM words WHERE NOT boring(word) AND {NS} GROUP BY word"))
    cand = defaultdict(list)
    for uid, w, n in db.execute(f"SELECT user_id, word, SUM(n) FROM words WHERE NOT boring(word) AND {NS} GROUP BY user_id, word HAVING SUM(n)>=?",
                                (SIG_QUIET_USES,)):
        if uid in P and REV.ok("signature", w, uid) and sig_ok(n, n / srv_words[w]):
            cand[uid].append((n * (n / srv_words[w]), w, n, n / srv_words[w]))
    sig, used = {}, set()
    for uid in ids:  # biggest chatters pick first so everyone gets a different word
        for score, w, n, share in sorted(cand.get(uid, []), reverse=True):
            if w not in used:
                sig[uid] = (w, n, round(share * 100))
                used.add(w)
                break

    eligible = [uid for uid in ids if P[uid]["msgs"] >= args.min_msgs]

    # awards: raw winners (for the trophy cabinet) and a de-duplicated five for the awards slide
    winners = {}
    for key, icon, metric in AWARDS:
        best = max(eligible, key=lambda i: metric(P[i]), default=None)
        if best is not None and metric(P[best]) > 0:
            winners[key] = (best, metric(P[best]))
    by_key = {a[0]: a for a in AWARDS}
    shown, seen = [], set()
    for key in SHOW_ORDER:
        if key in winners and winners[key][0] not in seen and len(shown) < 5:
            uid, v = winners[key]
            a = by_key[key]
            shown.append(dict(key=key, icon=a[1], name=name_of(uid), avatar=avatar_of(uid), v=v))
            seen.add(uid)
    wins = defaultdict(list)
    for key, (uid, v) in winners.items():
        wins[uid].append(key)
    trophies = sorted(wins, key=lambda i: (len(wins[i]), P[i]["msgs"]))[-5:]
    trophies = [dict(name=name_of(i), avatar=avatar_of(i), icons="".join(by_key[k][1] for k in wins[i]),
                     n=len(wins[i])) for i in trophies]

    # ----- server dict
    top = []
    for uid in ids[:5]:
        p = P[uid]
        top.append(dict(name=name_of(uid), avatar=avatar_of(uid), msgs=p["msgs"], days=len(p["days"]),
                        share=round(p["msgs"] * 100 / total, 1) if total else 0))
    mon_cov, months = {}, []
    for m in range(1, 13):
        ms, me = date(year, m, 1), (date(year + (m == 12), m % 12 + 1, 1) - timedelta(days=1))
        cov = (min(me, last_day) - ms).days + 1
        months.append(round(monthcount[m] / cov) if cov > 0 else None)
        mon_cov[m] = cov
    hl = None
    live = [m for m in range(1, 13) if mon_cov[m] >= 28 and monthcount[m]]  # full months only
    if len(live) >= 8:
        peak = max(live, key=lambda m: monthcount[m])
        for k in range(5, 2, -1):
            tail = [m for m in live if m != peak][-k:]
            if len(tail) == k and sum(monthcount[m] for m in tail) < monthcount[peak]:
                hl = dict(a=peak, av=monthcount[peak], b0=tail[0], b1=tail[-1],
                          bv=sum(monthcount[m] for m in tail))
                break
    busiest = None
    if daycount:
        o, n = daycount.most_common(1)[0]
        busiest = dict(date=date.fromordinal(o).isoformat(), n=n, mult=round(n / (total / span), 1))
    silent = any(date(year, 1, 1).toordinal() + i not in daycount for i in range(span))
    day0 = date(year, 1, 1).toordinal()
    local_day = {}  # "2026-03-05T13" (UTC hour) -> local date ordinal

    def to_local(hour):
        if hour not in local_day:
            utc = datetime.strptime(hour, "%Y-%m-%dT%H").replace(tzinfo=timezone.utc)
            local_day[hour] = utc.astimezone(tz).date().toordinal()
        return local_day[hour]

    # Stats that need the newer data are left out until the one-off catch-up has run (half the story misleads)
    ready = meta_get(db, "extra_ready") == "1" or not db.execute(
        "SELECT 1 FROM channels WHERE skip=0 AND last_id>0 AND extra_done=0 LIMIT 1").fetchone()
    busy_o = daycount.most_common(1)[0][0] if daycount else None
    mwords, musers, loudwords = defaultdict(Counter), defaultdict(set), Counter()
    umw, udw = defaultdict(Counter), defaultdict(Counter)  # (user, month) and (user, day) -> words
    pairs = Counter()  # (who replied, who they replied to) -> times
    if ready:
        for hour, uid, w, n, wcid in db.execute("SELECT day,user_id,word,n,channel_id FROM hwords WHERE NOT boring(word)"):
            o = to_local(hour)
            d = date.fromordinal(o)
            if d.year != year:
                continue
            mwords[d.month][w] += n          # server-wide stats keep every channel
            musers[(d.month, w)].add(uid)
            if o == busy_o:
                loudwords[w] += n
            if wcid in sens_ids:             # ...but a member's own words never come from a sensitive channel
                continue
            umw[(uid, d.month)][w] += n
            udw[(uid, datetime.strptime(hour, '%Y-%m-%dT%H').replace(tzinfo=timezone.utc).astimezone(tz_of(uid)).toordinal())][w] += n
        for a, b, n in db.execute(
                "SELECT m.author_id, COALESCE(m.reply_uid, t.author_id) AS who, COUNT(*) FROM messages m "
                "LEFT JOIN messages t ON t.id=m.reply_msg WHERE m.reply=1 AND m.ts>=? AND m.ts<? GROUP BY 1,2",
                (start, end)):
            if a in P and b in P and present(a) and present(b) and a != b:
                pairs[(a, b)] += n

    # word of the month: the word most "belonging" to that month, not just the most common one
    yearwords = Counter()
    for c in mwords.values():
        yearwords.update(c)
    monthwords, taken = [], set()
    for m in sorted(mwords):
        ranked = sorted(((n * n / yearwords[w], n, w) for w, n in mwords[m].items()
                         if n >= 5 and len(musers[(m, w)]) >= 3 and w not in taken
                         and REV.ok("month_words", w)), reverse=True)
        if ranked:
            monthwords.append([m, ranked[0][2], ranked[0][1]])
            taken.add(ranked[0][2])

    silence = None
    stamps.sort()
    if len(stamps) > 1:
        gap, a, uid = max((stamps[i][0] - stamps[i - 1][0], stamps[i - 1][0], stamps[i][1])
                          for i in range(1, len(stamps)))
        if gap >= 3600:
            silence = dict(hours=int(gap // 3600), date=datetime.fromtimestamp(a, tz).date().isoformat(),
                           name=name_of(uid) if present(uid) else None,
                           avatar=avatar_of(uid) if present(uid) else None)

    loud_who, loud_ch = Counter(), Counter()
    if busy_o:
        lo = datetime.combine(date.fromordinal(busy_o), datetime.min.time(), tz)
        for cid, uid in db.execute("SELECT channel_id,author_id FROM messages WHERE ts>=? AND ts<?",
                                   (int(lo.timestamp()), int((lo + timedelta(days=1)).timestamp()))):
            loud_who[uid] += 1
            loud_ch[chan_label(cid)] += 1
        n_day = sum(loud_who.values()) or 1
        busiest["talkers"] = [dict(name=name_of(u), avatar=avatar_of(u), n=n) for u, n in
                              [x for x in loud_who.most_common() if present(x[0])][:3]]
        busiest["words"] = [[w, n] for w, n in loudwords.most_common() if REV.ok("day_words", w)][:6]
        loud_pub = pub(loud_ch)
        busiest["channel"] = [[c, round(n * 100 / n_day)] for c, n in loud_pub.most_common(1)][0] if loud_pub else None

    duo_total = Counter()
    for (a, b), n in pairs.items():
        duo_total[(min(a, b), max(a, b))] += n
    duos = []
    for (a, b), _ in duo_total.most_common():
        if not pairs[(a, b)] or not pairs[(b, a)]:
            continue  # a duo goes both ways
        duos.append(dict(a=dict(name=name_of(a), avatar=avatar_of(a)), b=dict(name=name_of(b), avatar=avatar_of(b)),
                         ab=pairs[(a, b)], ba=pairs[(b, a)], ids=(a, b)))

    # ----- trading cards: one for every chatter, in rank order
    fav = {}
    for uid, key, n, url in db.execute("SELECT user_id,key,SUM(n),MAX(url) FROM emoji GROUP BY user_id,key"):
        if uid not in fav or (n, key) > fav[uid][0]:
            fav[uid] = ((n, key), emoji_ref(key, url))
    party_words = defaultdict(list)  # only words 3+ people use, so nothing unique to one person leaks
    for uid, w, n in db.execute(
            f"SELECT user_id,word,SUM(n) s FROM words WHERE NOT boring(word) AND {NS} AND word IN "
            f"(SELECT word FROM words WHERE {NS} GROUP BY word HAVING COUNT(DISTINCT user_id)>=3) "
            "GROUP BY user_id,word HAVING s>=3 ORDER BY s DESC, word"):
        if len(party_words[uid]) < 40 and REV.ok("user_words", w, uid):
            party_words[uid].append(w)

    def rarity_of(r):
        for name, floor, share in (("legendary", 1, .03), ("epic", 3, .10), ("rare", 6, .30), ("uncommon", 10, .60)):
            if r <= max(floor, math.ceil(n_chat * share)):
                return name
        return "common"

    cards = []
    for uid in ids:
        p, e = P[uid], fav.get(uid)
        firsts = sorted(p["first"].values())
        cards.append(dict(
            n=name_of(uid), a=avatar_of(uid), k=rank[uid], ra=rarity_of(rank[uid]), p=persona(p, rank[uid], n_chat),
            m=p["msgs"], re=p["reacts"], d=len(p["days"]), w=sig[uid][0] if uid in sig else None,
            ch=(pub(p["chans"]).most_common(1) or [(None, 0)])[0][0], pk=p["hours"].index(max(p["hours"])),
            e=e[0][1] if e else None, eu=e[1] if e else None, fm=(firsts[len(firsts) // 2] + DAY_STARTS) % 1440, v=party_words[uid]))

    for uid in quiet:
        cards.append(dict(n=name_of(uid), a=avatar_of(uid), k=n_chat + 1, ra="ghost", p="ghost", m=0, re=0, d=0,
                          w=None, ch=None, pk=None, e=None, eu=None, fm=None, v=[]))

    # ----- presence and games (optional, from the analytics snapshot)
    named = {str(uid): (name_of(uid), avatar_of(uid)) for uid in all_ids if str(uid) not in args.presence_optout}
    # Named presence slots (resident, idler, fortress, solo games) need real interaction, like the chat awards do.
    min_days, ref = args.presence_min_days, None
    if args.presence_days_from and int(args.presence_days_from) in P:
        ref = int(args.presence_days_from)
        min_days = len(P[ref]["days"])
    eligible = {str(uid) for uid in ids if P[uid]["msgs"] >= args.presence_min_msgs and len(P[uid]["days"]) >= min_days}
    if not args.no_presence:
        print(f"Presence slots: {args.presence_min_msgs}+ messages on {min_days}+ different days"
              f"{f' (that many days is {name_of(ref)}' + chr(39) + 's)' if ref else ''}; "
              f"{len(eligible)} of {len(ids)} members qualify.")
        if ref:
            print(f"  {name_of(ref)}: {P[ref]['msgs']} messages on {len(P[ref]['days'])} days"
                  f"{' (under the message floor, so would not qualify)' if P[ref]['msgs'] < args.presence_min_msgs else ''}.")
    print("STAGE: Loading presence data", flush=True)
    presence = load_presence(args, year, named, {str(uid): P[uid]["msgs"] for uid in ids},
                             {str(uid) for uid in all_ids}, eligible)
    if presence:
        for uid, c in zip(all_ids, cards):
            if str(uid) in args.presence_optout:
                continue
            pu = presence["users"].get(str(uid))
            c["pr"] = pu["pres"]["hours"] if pu else 0
            if not pu:
                continue
            if pu["games"]["top"]:
                c["gm"] = pu["games"]["top"][0]["name"]

    wordsrows = [r for r in db.execute(
        "SELECT word, SUM(n) n FROM words WHERE NOT boring(word) GROUP BY word HAVING COUNT(DISTINCT user_id)>=5 "
        "ORDER BY n DESC LIMIT 80") if REV.ok("server_words", r[0])][:5]
    emojirows = db.execute("SELECT key, SUM(n) n, MAX(url) FROM emoji GROUP BY key ORDER BY n DESC LIMIT 5").fetchall()
    remojirows = db.execute("SELECT key, SUM(n) n, MAX(url) FROM react_emoji GROUP BY key ORDER BY n DESC LIMIT 5").fetchall()
    gifrows = [(d.split(".")[0], n) for d, n in db.execute(
        "SELECT domain, SUM(n) FROM domains WHERE domain IN (%s) GROUP BY domain ORDER BY 2 DESC" %
        ",".join("?" * len(GIF_DOMAINS)), tuple(GIF_DOMAINS))]
    try:
        gifkw = [[w, n] for w, n in db.execute("SELECT word, SUM(n) n FROM gifwords GROUP BY word ORDER BY n DESC LIMIT 40")
                 if REV.ok("gif_words", w)][:5]
    except sqlite3.OperationalError:
        gifkw = []
    fame = []
    for fid, uid, n, text, kind, media, _ in top_fame(db, present, 3, "WHERE ts>=? AND ts<?", (start, end), skip=sens_ids):
        fame.append(dict(name=name_of(uid), avatar=avatar_of(uid), n=n,
                         kind=kind if kind in ("gif", "image") else "text",
                         text="" if args.no_quotes else (text or ""),
                         media=media if media and (args.out / media).exists() else None))
    icon_file = meta_get(db, "icon_file")
    icon = icon_file if icon_file and (args.out / icon_file).exists() else meta_get(db, "icon_url", "")
    icon_pal = json.loads(meta_get(db, "icon_pal", "null") or "null")
    top2 = round(sum(p["msgs"] for p in top[:2]) * 100 / total) if total else 0
    top5 = round(sum(p["msgs"] for p in top[:5]) * 100 / total, 1) if total else 0
    S = dict(
        name=meta_get(db, "name", "Your server"), icon=icon, pal=icon_pal, year=year, title=args.title, founded=args.founded,
        span=span, silent=silent, total=total, chatters=len(P), here=n_chat, quiet=len(quiet), wordtotal=wordtotal, files=files, reactions=reacts,
        top=top, top2share=top2, top5share=top5, wl=[round(x * 100 / (sum(wl_all) or 1)) for x in wl_all],
        wpm=round(wsum / wcnt, 1) if wcnt else 0, busiest=busiest, months=months, hl=hl,
        weekdays=wdays, hours=hours,
        channels=[dict(name=n, pct=round(c * 100 / total, 1)) for n, c in pub(chcount).most_common(5)] if total else [],
        words=[[w, n] for w, n in wordsrows], emoji=[[k, n, emoji_ref(k, u)] for k, n, u in emojirows],
        remojis=[[k, n, emoji_ref(k, u)] for k, n, u in remojirows],
        gifs=[[l, n] for l, n in gifrows], gif_total=sum(n for _, n in gifrows), gifkw=gifkw,
        rc=dict(sec=round(span * 86400 / total) if total else 0,
                rmin=round(span * 1440 / reacts) if reacts else 0,
                umin=round(span * 1440 / files) if files else 0,
                perday=round(total / span) if span else 0),
        fame=fame,
        sig=[dict(name=name_of(u), avatar=avatar_of(u), word=sig[u][0], wordn=sig[u][1]) for u in ids[:3] if u in sig],
        trophies=trophies,
        awards=[dict(key=k, icon=by_key[k][1], name=name_of(winners[k][0]), avatar=avatar_of(winners[k][0]), v=winners[k][1])
                for k in SHOW_ORDER if k in winners], guess=slider(total),
        days=[daycount[day0 + i] for i in range(span)], monthwords=monthwords, silence=silence, duos=duos,
        cards=cards)
    S["ubase"] = ubase
    S["uw"] = [week_bins.get(i, 0) for i in range((max(week_bins, default=0) // 48 + 1) * 48)]
    S["tzn"] = args.tz
    S["localised"] = bool(resolver and resolver.by_user)
    print("STAGE: Building the globe", flush=True)
    if resolver and resolver.by_user and build_globe and not args.no_globe:
        S["globe"] = build_globe(all_ids, resolver, args.globe_optout)
    if presence:
        S["pres"], S["games"] = presence["server"]["pres"], presence["server"]["games"]
    botx = {"server": {}, "users": {}}
    if botlogs and not args.no_botlogs:
        try:
            print("STAGE: Reading bot data", flush=True)
            botx = botlogs.build(db, year, tz, present, name_of, avatar_of, chan_label_pub, welcome=ready)
        except Exception as e:  # noqa: BLE001
            print(f"Level, edit, join and fireboard slides skipped: {e!r}")
        S.update(botx["server"])
        print("Bot slides: " + (", ".join(k for k in ("lv", "ed", "cg", "fb") if k in S) or "none (no data yet)") + ".")
    print("STAGE: Counting noises", flush=True)
    nz, nzu = den_noises.build(db, start, end, present, name_of, avatar_of, sens_ids)
    if nz:
        S["nz"] = nz
    else:
        print("Noise slides skipped: nothing counted yet (run a full rescan).")
    # trophy cabinet: every award, including levels and presence
    cab = {}
    level_icons = dict(climber="🧗", sprinter="🏃", xp="🔋")
    for a in S["awards"] + S.get("lv", {}).get("awards", []) + S.get("pres", {}).get("awards", []):
        if a.get("name"):
            c = cab.setdefault(a["name"], dict(name=a["name"], avatar=a.get("avatar"), icons="", n=0))
            c["icons"] += a.get("icon") or level_icons[a["key"]]
            c["n"] += 1
    S["trophies"] = sorted(cab.values(), key=lambda c: c["n"])

    # group photo order: average of message rank and word rank
    def ranks(key):
        return {u: i for i, u in enumerate(sorted(all_ids, key=lambda u: -(P[u][key] if u in P else 0)))}
    by_msgs, by_words = ranks("msgs"), ranks("wsum")
    S["roll"] = [dict(name=name_of(u), avatar=avatar_of(u))
                 for u in sorted(all_ids, key=lambda u: by_msgs[u] + by_words[u])]
    words_total = sum(P[u]["wsum"] for u in ids) or 1
    S["wtop"] = [dict(name=name_of(u), avatar=avatar_of(u), share=round(P[u]["wsum"] * 100 / words_total, 1))
                 for u in sorted(ids, key=lambda u: -P[u]["wsum"])[:5]]

    for k in ("sec", "rmin", "umin"):  # these are shown as "every N seconds/minutes"
        S["rc"][k] = max(S["rc"][k], 1) if total else 0

    mine = defaultdict(Counter)
    for ts, uid in stamps:
        mine[uid][min(max(datetime.fromtimestamp(ts, tz_of(uid)).date().toordinal(), _d_first), _d_last)] += 1

    def soulmate(uid):
        """The person this one goes back and forth with most, described only by clues."""
        best = max(((math.sqrt(pairs[(uid, o)] * pairs[(o, uid)]), pairs[(uid, o)] + pairs[(o, uid)], -i, o)
                    for i, o in enumerate(ids) if o != uid and pairs[(uid, o)] and pairs[(o, uid)]), default=None)
        if best is None or best[1] < 5:
            return None
        o = best[3]
        i = ids.index(o)
        c = cards[i]

        def part(h):
            return "night" if h < 5 else "morning" if h < 12 else "afternoon" if h < 17 else "evening"

        def clues(x):
            w = x["w"]
            return (part(x["pk"]), x["ch"], x["ra"], x["p"], x["e"] if c["e"] else None,
                    (w[0], len(w)) if w and c["w"] else None)

        lookalikes = sum(1 for j, x in enumerate(cards) if x["m"] and all_ids[j] != uid and clues(x) == clues(c))
        mate_ids[uid] = o
        salt = secrets.token_hex(6)
        key = 2166136261
        for byte in f"{salt}:{i}".encode():
            key = ((key ^ byte) * 16777619) & 0xFFFFFFFF
        initial = c["n"][0].upper()
        return dict(salt=salt, key=key, sent=pairs[(uid, o)], got=pairs[(o, uid)], part=part(c["pk"]),
                    ch=c["ch"], ra=c["ra"], p=c["p"], e=c["e"], eu=c["eu"], w=c["w"], initial=initial,
                    first=initial if lookalikes > 1 else None)  # extra clue only if the rest can't narrow it down

    # ----- the extra personal slides
    mate_ids, own_words, own_emoji = {}, defaultdict(list), defaultdict(list)
    for uid, w, n in db.execute(f"SELECT user_id,word,SUM(n) s FROM words WHERE NOT boring(word) AND {NS} "
                                "GROUP BY user_id,word ORDER BY s DESC, word"):
        if len(own_words[uid]) < 5 and REV.ok("user_words", w, uid):
            own_words[uid].append([w, n])
    for uid, k, n, url in db.execute("SELECT user_id,key,SUM(n) s,MAX(url) FROM emoji GROUP BY user_id,key ORDER BY s DESC, key"):
        if len(own_emoji[uid]) < 5:
            own_emoji[uid].append([k, n, emoji_ref(k, url)])
    # earliest message ever seen per person, from the one-off history scan (empty if it never ran)
    first_ever = dict(db.execute("SELECT user_id, ts FROM firsts"))
    times, clock24 = defaultdict(list), {}
    for ts, uid in stamps:  # already in time order
        times[uid].append(ts)
    for uid in ids:
        v = [0] * 24
        for slot, n in P[uid]["uh"].items():
            v[(ubase + slot * 1800) // 3600 % 24] += n
        clock24[uid] = [n / P[uid]["msgs"] for n in v]

    def extras(uid):
        p, x = P[uid], {}
        x["ch"] = [[c, round(n * 100 / p["msgs"], 1)] for c, n in pub(p["chans"]).most_common(5)]
        x["words"], x["emoji"] = own_words[uid], own_emoji[uid]
        x["fame"] = [dict(n=n, kind=kind if kind in ("gif", "image") else "text",
                          text="" if args.no_quotes else (text or ""),
                          media=media if media and (args.out / media).exists() else None)
                     for _, _, n, text, kind, media, _ in
                     top_fame(db, present, 3, "WHERE author_id=? AND ts>=? AND ts<?", (uid, start, end), skip=sens_ids)]
        x["mw"] = []
        year_w = Counter()
        for m in range(1, 13):
            year_w.update(umw.get((uid, m), {}))
        for m in range(1, 13):
            best = max(((n * n / year_w[w], n, w) for w, n in umw.get((uid, m), {}).items()
                        if n >= 3 and REV.ok("month_words", w, uid)), default=None)
            if best:
                x["mw"].append([m, best[2], best[1]])
        o, n = max(mine[uid].items(), key=lambda kv: kv[1])
        lo = int(datetime.combine(date.fromordinal(o), datetime.min.time(), tz_of(uid)).timestamp())
        where = db.execute("SELECT channel_id, COUNT(*) FROM messages WHERE author_id=? AND ts>=? AND ts<? "
                           "GROUP BY 1", (uid, lo, lo + 86400)).fetchall()
        top_ch = Counter()
        for cid, c in where:
            top_ch[chan_label(cid)] += c
        top_ch = pub(top_ch)
        x["loud"] = dict(date=date.fromordinal(o).isoformat(), n=n,
                         words=[kv for kv in udw[(uid, o)].most_common() if REV.ok("day_words", kv[0], uid)][:5],
                         ch=top_ch.most_common(1)[0][0] if top_ch else None)
        x["said"], x["starters"], x["mentioned"] = p["wsum"], p["starters"], mentioned[uid]
        firsts = sorted(p["first"].values())
        x["usual"] = (firsts[len(firsts) // 2] + DAY_STARTS) % 1440 if len(firsts) >= 5 else None
        # Den age counts from the EARLIEST sign of this person: their join date, their first message
        # this year, or their first message ever (from the history scan), whichever came first.
        # A join date can be later than their real start (people leave and rejoin), so don't trust it alone.
        j = (members or {}).get(str(uid))
        marks = [t for t in (j, first_ever.get(uid), times[uid][0] if times[uid] else 0) if t]
        if marks:
            since = datetime.fromtimestamp(min(marks), tz).date()
            x["joined"] = dict(date=since.isoformat(), days=max(0, (last_day - since).days))
        mate = mate_ids.get(uid)  # never list or hint at the soulmate: it's a guessing game
        cast = sorted(((pairs[(uid, o)] + pairs[(o, uid)], -i, o) for i, o in enumerate(ids)
                       if o not in (uid, mate) and pairs[(uid, o)] and pairs[(o, uid)]), reverse=True)[:3]
        x["cast"] = [dict(name=name_of(o), avatar=avatar_of(o), n=n) for n, _, o in cast]
        ts = times[uid]
        best, a = (0, 0, 0), 0
        for i in range(len(ts)):
            if i and ts[i] - ts[i - 1] > 1800:  # half an hour of quiet ends a sitting
                a = i
            best = max(best, (i - a + 1, ts[i] - ts[a], ts[a]))
        if best[0] >= 5:
            x["sit"] = dict(n=best[0], mins=max(1, best[1] // 60), ts=int(best[2]),
                            date=datetime.fromtimestamp(best[2], tz_of(uid)).date().isoformat())
        if p["msgs"] >= 50:
            twin = max(((sum(map(min, clock24[uid], clock24[o])), -i, o) for i, o in enumerate(ids)
                        if o not in (uid, mate) and P[o]["msgs"] >= 100), default=None)
            if twin:
                x["twin"] = dict(name=name_of(twin[2]), avatar=avatar_of(twin[2]), pct=round(twin[0] * 100))
        turf = max(((n / chcount[c], n, c) for c, n in pub(p["chans"]).items() if n >= 20 and chcount[c] >= 100),
                   default=None)
        if turf:
            x["turf"] = dict(ch=turf[2], pct=round(turf[0] * 100), n=turf[1])
        return x

    # ----- per-user dicts
    out = {}

    def add_presence(d, uid):
        if not presence:  # no analytics at all: don't claim anyone was never online
            return
        pu = presence["users"].get(str(uid))
        if pu:
            d["pres"], d["games"] = pu["pres"], pu["games"]
        else:
            d["ghost"] = True

    def pal_of(uid):
        raw = (users.get(uid) or {}).get("pal")
        return json.loads(raw) if raw else None

    for i, uid in enumerate(quiet):
        d = dict(name=name_of(uid), avatar=avatar_of(uid), pal=pal_of(uid), msgs=0, rank=n_chat + 1,
                 me=n_chat + i, n=len(all_ids), tied=len(quiet) - 1, span=span, mentioned=mentioned[uid],
                 awards=[], mate=None, cal=[0] * span)
        add_presence(d, uid)
        out[uid] = d

    for uid in ids:
        p, r = P[uid], rank[uid]
        rank_i = ids.index(uid)
        other = ids[1] if rank_i == 0 and len(ids) > 1 else ids[rank_i - 1] if rank_i > 0 else None
        rival = None
        if other is not None:
            ahead = p["msgs"] > P[other]["msgs"]
            gap = abs(p["msgs"] - P[other]["msgs"])
            chaser = P[other] if ahead else p
            rate = max(chaser["msgs"] / span, 1)
            rival = dict(name=name_of(other), avatar=avatar_of(other), msgs=P[other]["msgs"], ahead=ahead,
                         gap=gap, days=max(1, math.ceil(gap / rate)))
        w = sig.get(uid)
        wlp = sum(p["wl"]) or 1
        awards = []
        for key in SHOW_ORDER:
            if key in winners and winners[key][0] == uid:
                awards.append(dict(key=key, icon=by_key[key][1], v=winners[key][1]))
        d = dict(
            name=name_of(uid), avatar=avatar_of(uid), pal=pal_of(uid),
            msgs=p["msgs"], rank=r, n=n_chat, mult=round(p["msgs"] / mean_msgs, 1), share=round(p["msgs"] * 100 / total, 1),
            perday=round(p["msgs"] / max(len(p["days"]), 1)), mins=round(span * 1440 / p["msgs"], 1),
            days=len(p["days"]), span=span, nightpct=pct(p["night"], p["msgs"]), earlypct=pct(p["early"], p["msgs"]),
            word=w[0] if w else None, wordn=w[1] if w else 0, wordshare=w[2] if w else 0,
            wl=[round(x * 100 / wlp) for x in p["wl"]], wpm=p["wpm"], reacts=p["reacts"],
            reactshare=pct(p["reacts"], reacts, 1), awards=awards, rival=rival, guess=slider(p["msgs"]))
        d["me"] = rank_i
        d["hours"] = p["hours"]  # in the sheet's timezone: the fallback when the page can't read the device's
        d["uh"] = [x for kv in sorted(p["uh"].items()) for x in kv]
        d["tzn"], d["tzo"] = resolver.spec(uid) if resolver else (args.tz, None)
        d["cal"] = [mine[uid][day0 + i] for i in range(span)]
        d["mm"] = [0] * 12  # their messages month by month, in the server's calendar
        for o, c in mine[uid].items():
            od = date.fromordinal(o)
            if od.year == year:
                d["mm"][od.month - 1] += c
        d.update({k: v for k, v in botx["users"].get(uid, {}).items()})
        if nz:
            d["nz"] = nzu.get(uid, dict(total=0, faces=0))
        d["mate"] = soulmate(uid)
        d["x"] = extras(uid)  # after soulmate(), so it can leave them out
        add_presence(d, uid)
        out[uid] = d
    return S, out


# ---------------------------------------------------------------- rendering helpers
def dump(o):
    return json.dumps(o, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


# ---------------------------------------------------------------- copy, tone and translation
STRINGS = HERE / "den_debrief_strings.json"
PLACEHOLDER_RE = re.compile(r"\{\w+\}")
TRANSLATE_MODEL = "claude-sonnet-5-5"


def ask_claude(chunk, lang, key):
    prompt = (f"Translate the values of this JSON object into the language with code '{lang}'. They are short, "
              "playful lines for a year-in-review of a Discord server. Keep the tone natural for that language. "
              "Keep every {placeholder} exactly as written, and keep emoji. Reply with only the JSON object, "
              "same keys.\n\n" + json.dumps(chunk, ensure_ascii=False))
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=json.dumps(dict(model=os.environ.get("DEN_TRANSLATE_MODEL") or TRANSLATE_MODEL, max_tokens=16000,
                             messages=[dict(role="user", content=prompt)])).encode(),
        headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        reply = json.load(r)
    text = "".join(b.get("text", "") for b in reply["content"] if b.get("type") == "text")
    return json.loads(text[text.index("{"):text.rindex("}") + 1])


def load_strings(lang="en", tone=None):
    """The copy for one tone, translated if asked. Translations are cached by the English line."""
    if not STRINGS.exists():
        raise RuntimeError(f"Strings file not found: {STRINGS}")
    data = json.loads(STRINGS.read_text(encoding="utf-8"))
    copy = dict(data["base"])
    copy.update(data.get(tone) or {})
    if lang.lower().split("-")[0] == "en":
        return copy
    cache_file = HERE / f"strings_{lang}.json"
    cache = json.loads(cache_file.read_text(encoding="utf-8")) if cache_file.exists() else {}
    todo = list(dict.fromkeys(v for v in copy.values() if v not in cache))
    if todo:
        key = os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise RuntimeError(f"--lang {lang}: {len(todo)} lines still need translating. "
                     "Put ANTHROPIC_API_KEY in .env (or the environment).")
        print(f"Translating {len(todo)} lines into {lang}...")
        for i in range(0, len(todo), 60):
            chunk = {str(j): v for j, v in enumerate(todo[i:i + 60])}
            try:
                got = ask_claude(chunk, lang, key)
            except Exception as e:  # noqa: BLE001
                print(f"  (translation request failed: {e}; those lines stay in English for now)")
                continue
            for j, src in chunk.items():
                out = got.get(j)
                if isinstance(out, str) and sorted(PLACEHOLDER_RE.findall(out)) == sorted(PLACEHOLDER_RE.findall(src)):
                    cache[src] = out
            cache_file.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
    return {k: cache.get(v, v) for k, v in copy.items()}


def data_uri(path):
    """Embed a local picture so the share-card canvas can always export it, even from file://."""
    if not path.is_file():
        return None
    kind = {"jpg": "jpeg"}.get(path.suffix[1:], path.suffix[1:])
    raw = path.read_bytes()
    if len(raw) > 80_000:  # big (usually animated) avatars: the share card only needs a small still
        try:
            import io
            from PIL import Image
            im = Image.open(io.BytesIO(raw))
            im.seek(0)
            im = im.convert("RGBA")
            im.thumbnail((256, 256))
            buf = io.BytesIO()
            im.save(buf, "PNG", optimize=True)
            kind, raw = "png", buf.getvalue()
        except Exception:  # noqa: BLE001
            pass
    return f"data:image/{kind};base64," + base64.b64encode(raw).decode()


# ---------------------------------------------------------------- rendering
def ambient_tag():
    """The background script as a <script> tag, comments stripped. Optional: without the file the pages simply keep
    their plain background."""
    if not AMBIENT.exists():
        return ""
    js = re.sub(r"/\*.*?\*/", "", AMBIENT.read_text(encoding="utf-8"), flags=re.S)
    js = re.sub(r"(^|[\s;{}),])//[^\n]*", r"\1", js, flags=re.M)
    return f"<script>{js}</script>"


def teaser_page(copy, lang, pal):
    """The countdown page. It must not give anything away, even to someone reading its source: it gets the
    teaser.* lines and the colours and nothing else, and the sound engine goes in without its comments."""
    music = re.sub(r"/\*.*?\*/", "", MUSIC.read_text(encoding="utf-8"), flags=re.S)
    music = re.sub(r"(^|[\s;{}),])//[^\n]*", r"\1", music, flags=re.M)
    music += "\nMx.drift(3);\n"  # countdown music: changes 3x further apart, one layer at a time, faded
    words = {k: v for k, v in copy.items() if k.startswith("teaser.") or k == "ui.music"}
    return (TEASER.read_text(encoding="utf-8")
            .replace("__TITLE__", words["teaser.title"].replace("<", "&lt;"))
            .replace("/*__MUSIC__*/", music)
            .replace("</body>", ambient_tag() + "</body>", 1)
            .replace("__DATA__", dump(dict(L=words, lang=lang, pal=pal))))


def render(db, args):
    print("STAGE: Building the pages", flush=True)
    if not TEMPLATE.exists():
        raise RuntimeError(f"Template not found: {TEMPLATE}")
    if not MUSIC.exists():
        raise RuntimeError(f"Soundtrack engine not found: {MUSIC} (keep it next to the template)")
    if not TEASER.exists():
        raise RuntimeError(f"Teaser page not found: {TEASER} (keep it next to the template)")
    tpl = (TEMPLATE.read_text(encoding="utf-8").replace("/*__MUSIC__*/", MUSIC.read_text(encoding="utf-8"))
           .replace("</body>", ambient_tag() + "</body>", 1))
    out = args.out
    (out / "u").mkdir(parents=True, exist_ok=True)
    copy = load_strings(args.lang, args.tone)
    if botlogs and not args.no_botlogs:
        botlogs.refresh_bot_state(db, int(meta_get(db, "guild") or args.guild or 0))
    print("STAGE: Saving emoji", flush=True)
    fetch_emoji_assets(db, out)  # saves custom emoji images next to the pages (skips ones already saved)
    print("STAGE: Counting stats", flush=True)
    S, U = compute(db, args)
    note = HERE / "letter.txt"
    S["letter"] = note.read_text(encoding="utf-8").strip() if note.exists() else "[Your letter goes here.]"
    title = f"{S['name']}: {S['title']} {S['year']}"

    def page(data):
        data.update(L=copy, lang=args.lang)
        return tpl.replace("__TITLE__", title.replace("<", "&lt;")).replace("__DATA__", dump(data))

    def server_part(owner=None):
        """The server data for one page. A personal page leaves its owner out of the duo list,
        which would otherwise give their soulmate away."""
        duos = [{k: v for k, v in d.items() if k != "ids"} for d in S["duos"] if owner not in d["ids"]]
        seen, picked = set(), []  # each member appears in one pair only
        for d in sorted(duos, key=lambda d: -(d["ab"] + d["ba"])):
            names = {d["a"]["name"], d["b"]["name"]}
            if not names & seen:
                seen |= names
                picked.append(d)
        return dict(S, duos=picked[:5])

    print("STAGE: Writing the pages", flush=True)
    (out / "index.html").write_text(page(dict(mode="server", s=server_part(), base="")), encoding="utf-8")
    (out / "teaser.html").write_text(teaser_page(copy, args.lang, S.get("pal")), encoding="utf-8")
    links = []
    for uid, u in U.items():
        tok = db.execute("SELECT token FROM users WHERE id=?", (uid,)).fetchone()[0]
        if not tok:
            tok = secrets.token_urlsafe(9)
            db.execute("UPDATE users SET token=? WHERE id=?", (tok, uid))
        u["avatarData"] = data_uri(out / u["avatar"]) if u["avatar"].startswith("assets/") else None
        (out / "u" / f"{tok}.html").write_text(page(dict(mode="user", s=server_part(uid), u=u, base="../")), encoding="utf-8")
        links.append((u["rank"], u["name"], f"u/{tok}.html"))
    db.commit()
    # drop pictures of people who have left, so they aren't still being served
    present = load_members(db)[1]
    for uid, f in db.execute("SELECT id,avatar_file FROM users WHERE avatar_file IS NOT NULL").fetchall():
        if not present(uid):
            (out / f).unlink(missing_ok=True)
    for uid, f in db.execute("SELECT author_id,media FROM fame WHERE media IS NOT NULL").fetchall():
        if not present(uid):
            (out / f).unlink(missing_ok=True)
    # drop pages of people who no longer qualify
    keep = {Path(l[2]).name for l in links}
    for f in (out / "u").glob("*.html"):
        if f.name not in keep:
            f.unlink()
    links.sort()
    (out / "links.txt").write_text("\n".join(f"{r}\t{n}\t{p}" for r, n, p in links) + "\n", encoding="utf-8")
    print(f"\nWrote {out / 'index.html'} and {len(links)} personal pages ({out / 'links.txt'} lists them).")
    print(f"Server: {S['total']:,} messages, {S['chatters']} chatters. Open {out / 'index.html'} in a browser.")
    if db.execute("SELECT 1 FROM channels WHERE skip=0 AND last_id>0 AND extra_done=0 LIMIT 1").fetchone() \
            and meta_get(db, "extra_ready") != "1":
        print("Soulmates, reply duos and words of the month are left out: run once without --render-only "
              "so the one-off catch-up can fill them in.")
    return S, U


# ---------------------------------------------------------------- main
async def run_for_guild(guild, args, *, strings_ready=False, offload_render=False, review_hook=None):
    """Crawl + render using an already-connected guild (no new Discord client).

    Used by the Botkisser integration so the debrief runs inside the existing bot
    process (no second bot connection).
    """
    args.out.mkdir(parents=True, exist_ok=True)
    db = open_db(args.db)
    try:
        if not args.render_only:
            if not strings_ready:
                if offload_render:
                    await asyncio.to_thread(load_strings, args.lang, args.tone)
                else:
                    load_strings(args.lang, args.tone)
            have = meta_get(db, "year")
            if have and int(have) != args.year:
                raise RuntimeError(f"{args.db} holds {have} data; use a different --db for {args.year}.")
            tz = ZoneInfo(args.tz)
            t0 = time.time()
            result = await crawl(None, guild, args, db, tz)
            if result is False:
                return False
            print("Saving avatars, icon and hall-of-fame pictures...", flush=True)
            gem = [(f":{e.name}:", e.id, e.animated) for e in guild.emojis]
            await asyncio.to_thread(fetch_assets, db, args.out, args, gem)
            print(f"Crawl finished in {time.time() - t0:.0f}s.", flush=True)
        if review_hook is not None:  # e.g. the /debrief-admin render review:true walkthrough in Discord
            if await review_hook(db, args) is False:
                return False
        if offload_render:
            await asyncio.to_thread(render, db, args)
        else:
            render(db, args)
        return True
    finally:
        db.close()


def load_env(path=HERE / ".env"):
    """Tiny .env reader (KEY=value lines) so the token never has to be retyped."""
    # Also fall back to the Botkisser repo root when running inside Botkisser.
    candidates = [path, HERE.parent.parent / ".env", Path.cwd() / ".env"]
    seen = set()
    for p in candidates:
        try:
            rp = p.resolve()
        except OSError:
            rp = p
        if rp in seen or not p.exists():
            continue
        seen.add(rp)
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip().removeprefix("export ").strip(), v.strip().strip("'\""))


def parse_args(argv=None):
    load_env()
    ap = argparse.ArgumentParser(description="Den Debrief: Discord server year-in-review")
    ap.add_argument("--guild", type=int, default=int(os.environ.get("DISCORD_GUILD") or 0) or None,
                    help="server ID (or set DISCORD_GUILD in .env; optional with --render-only)")
    ap.add_argument("--year", type=int, default=datetime.now().year)
    ap.add_argument("--tz", default=os.environ.get("DEN_TZ", "UTC"), help="e.g. Australia/Sydney (for hour/day charts)")
    ap.add_argument("--tz-file", default=os.environ.get("DEN_TZ_FILE") or (
                        str(HERE / "den_timezones.csv") if (HERE / "den_timezones.csv").exists() else None),
                    help="timezone sheet (.csv, .xlsx or .numbers) giving each person their own timezone, so hour-of-day "
                         "stats use their local time. Default: den_timezones.csv next to this script, if present")
    ap.add_argument("--tz-db", default=os.environ.get("DEN_TZ_DB") or None,
                    help="SQLite DB path containing user_timezones table (preferred over sheet when present)")
    ap.add_argument("--tz-min-confidence", choices=["low", "medium", "high"], default="low",
                    help="lowest confidence of an inferred (not overridden) timezone to trust; weaker guesses use --tz")
    ap.add_argument("--db", default="den_debrief.db", type=Path)
    ap.add_argument("--out", default="den-debrief", type=Path, help="output folder")
    ap.add_argument("--title", default="Den Debrief")
    ap.add_argument("--founded", default="2024-10-16", help="the day the server started (YYYY-MM-DD), for the \"how old is the Den\" line")
    ap.add_argument("--lang", default=os.environ.get("DEN_LANG") or "en",
                    help="language code for the copy, e.g. es, fr, ja (needs ANTHROPIC_API_KEY the first time)")
    ap.add_argument("--tone", choices=["gentle", "spicy"], help="softer or meaner teasing lines")
    ap.add_argument("--exclude", default="", help="comma-separated channel IDs to skip")
    ap.add_argument("--workers", type=int, default=6,
                    help="channels read at the same time (default 6; Discord limits each channel separately, "
                         "so more workers is faster until you hit its overall limit)")
    ap.add_argument("--no-ui", action="store_true", help="plain log lines instead of the live progress display")
    ap.add_argument("--no-menu", action="store_true",
                    help="don't show the channel picker; reuse the choices saved last time (for unattended runs)")
    ap.add_argument("--ignore-categories", default=IGNORE_WORDS,
                    help="categories whose name contains one of these words start out ignored in the picker "
                         f"(comma-separated, default: {IGNORE_WORDS})")
    ap.add_argument("--include-private", action="store_true", help="also read channels hidden from most members (off by default)")
    ap.add_argument("--public-threshold", type=float, default=0.5,
                    help="a channel is read only if at least this share of members can see it (default 0.5)")
    ap.add_argument("--no-quotes", action="store_true", help="never store or show message text")
    ap.add_argument("--no-globe", action="store_true", help="leave out the globe slide (where members are, from the timezone sheet)")
    ap.add_argument("--globe-optout", default=os.environ.get("DEN_GLOBE_OPTOUT", ""),
                    help="comma-separated member IDs left off the globe (counted as unplaced)")
    ap.add_argument("--no-presence", action="store_true", help="leave out the presence and games slides")
    ap.add_argument("--presence-min-msgs", type=int, default=75,
                    help="messages needed to take a named presence slot: resident, idler, fortress, solo games (default 75)")
    ap.add_argument("--presence-min-days", type=int, default=10,
                    help="different days with a message needed for those slots (default 10)")
    ap.add_argument("--presence-days-from", default=os.environ.get("DEN_PRESENCE_DAYS_FROM", "0"),
                    metavar="ID", help="use this member's number of active days as the days requirement instead of "
                    "--presence-min-days (default: 0 = use --presence-min-days)")
    ap.add_argument("--presence-optout", default=os.environ.get("DEN_PRESENCE_OPTOUT", ""),
                    help="comma-separated member IDs kept out of named presence and games slides and card backs")
    ap.add_argument("--min-msgs", type=int, default=100, help="messages needed to win an award (every member gets a page)")
    ap.add_argument("--rescan-days", type=int, default=7, help="re-read this many recent days each run")
    ap.add_argument("--render-only", action="store_true", help="rebuild pages from the database, no Discord")
    ap.add_argument("--no-first-scan", action="store_true",
                    help="skip reading each channel from the beginning to find everyone's earliest message "
                         "(the Den age slide then uses the join date and this year's first message only)")
    ap.add_argument("--no-botlogs", action="store_true",
                    help="leave out the level, edit, join/leave and fireboard slides (skips the bot's data and log channels)")
    ap.add_argument("--bot-dir", help="the bot's folder (default: found on the mounted Pi drive; or DEN_BOT_DIR)")
    ap.add_argument("--xp-check", action="store_true",
                    help="check whether the bot's XP was earned this year or carried over, then exit")
    ap.add_argument("--word-people", type=int, default=0, metavar="N",
                    help="with --word-report: only the N biggest chatters' favourite words (default: everyone)")
    ap.add_argument("--review", action="store_true",
                    help="before rendering, walk through the sensitive-channel list and the words each stat would show, "
                         "and mark any that must not be used (saved in the review file; see den_review.py)")
    ap.add_argument("--review-file", type=Path, default=None,
                    help="where the review choices live (default: den_review.json next to the database, or DEN_REVIEW_FILE)")
    ap.add_argument("--word-report", action="store_true",
                    help="print the words the slides would show and the ones the filter hides (tune: den_words.json), then exit")
    a = ap.parse_args(argv)
    if a.bot_dir:
        os.environ["DEN_BOT_DIR"] = a.bot_dir
    a.exclude = {int(x) for x in re.split(r"[,\s]+", a.exclude) if x}
    a.presence_optout = {x for x in re.split(r"[,\s]+", a.presence_optout) if x}
    a.globe_optout = {x for x in re.split(r"[,\s]+", a.globe_optout) if x}
    a.workers = max(1, a.workers)
    if not re.fullmatch(r"[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*", a.lang):
        ap.error("--lang should look like es, fr or pt-BR")
    return a


def word_report(db, show=100, cut=60, people=0, rev=None):
    """What the word slides would show, and what the filter is hiding. Tune with den_words.json."""
    rows = db.execute("SELECT word, SUM(n), COUNT(DISTINCT user_id) FROM words GROUP BY word ORDER BY 2 DESC LIMIT 2000").fetchall()
    kept = [r for r in rows if not boring(r[0])][:show]
    gone = [r for r in rows if boring(r[0])][:cut]
    def cols(items, width=4):
        for i in range(0, len(items), width):
            print("  " + "".join(f"{w} ({n:,}/{u})".ljust(26) for w, n, u in items[i:i + width]))
    print(f"\nSHOWN: the server's top {len(kept)} words (uses/people). Boring ones in here? Add them to \"ban\" in den_words.json.")
    cols(kept)
    print(f"\nHIDDEN: the {len(gone)} most-used words the filter cut. Something fun in here? Add it to \"keep\".")
    cols(gone)
    people_words(db, top=people, rev=rev)
    print()


def people_words(db, top=12, alts=3, rev=None):
    """Each current member's signature word as the pages will pick it (biggest chatters choose first, nobody
    shares a word), plus the next best few. Only people who may be named appear; check the picks for boring words."""
    present = load_members(db)[1]
    rev = rev or den_review.Review()
    sens = rev.sensitive_ids(db.execute("SELECT id, name, parent_id FROM channels").fetchall())
    ns = "channel_id NOT IN (%s)" % (",".join(str(int(i)) for i in sens) or "NULL")  # same rule as the pages
    srv = dict(db.execute(f"SELECT word, SUM(n) FROM words WHERE NOT boring(word) AND {ns} GROUP BY word"))
    cand = defaultdict(list)
    for uid, w, n in db.execute(f"SELECT user_id, word, SUM(n) FROM words WHERE NOT boring(word) AND {ns} "
                                "GROUP BY user_id, word HAVING SUM(n)>=?", (SIG_QUIET_USES,)):
        if rev.ok("signature", w, uid) and sig_ok(n, n / srv[w]):
            cand[uid].append((n * (n / srv[w]), w, n, n / srv[w]))
    names = {r[0]: clean_name(r[1]) for r in db.execute("SELECT id, name FROM users")}
    order = [r[0] for r in db.execute("SELECT author_id, COUNT(*) c FROM messages GROUP BY author_id ORDER BY c DESC")
             if present(r[0])]
    used, out = set(), []
    for uid in order:
        ranked = sorted(cand.get(uid, []), reverse=True)
        pick = next(((w, n, sh) for _, w, n, sh in ranked if w not in used), None)
        if pick:
            used.add(pick[0])
        rest = [w for _, w, _, _ in ranked if not pick or w != pick[0]][:alts]
        out.append((names.get(uid, str(uid)), pick, rest))
    print(f"\nFAVOURITE WORDS: the {len(out)} members by messages sent (word, uses, share of the server's uses; then runners-up).")
    for name, pick, rest in out[:top] if top else out:
        if pick:
            print(f"  {name[:22]:<22} {pick[0]} ({pick[1]:,}, {round(pick[2] * 100)}%)   also: {', '.join(rest) or '-'}")
        else:
            print(f"  {name[:22]:<22} (no word that is really theirs)")


def _year_bounds(db, args):
    tz = ZoneInfo(args.tz)
    year = int(meta_get(db, "year", args.year))
    return int(datetime(year, 1, 1, tzinfo=tz).timestamp()), int(datetime(year + 1, 1, 1, tzinfo=tz).timestamp())


def review_channels(db, args):
    """Step 1 of --review: (rules, the channel list to mark)."""
    rev = den_review.load(args, args.db)
    return rev, den_review.channel_section(db, rev, *_year_bounds(db, args))


def review_words(db, args, rev):
    """Step 2 of --review: runs the numbers under the rules saved so far and lists what each stat would show."""
    S, U = compute(db, args)
    return den_review.word_sections(S, U, rev)


def review_cli(db, args, inp=input):
    """Terminal version of --review. Returns False if the person chose not to go on to render."""
    print("\n== Review ==  Your choices are saved in " + str(den_review.load(args, args.db).path) + ".")
    rev, ch = review_channels(db, args)
    den_review.run_cli([ch], rev, inp=inp)
    print("\nWorking out what each stat would show (this takes a minute)...")
    secs = review_words(db, args, rev)
    den_review.run_cli(secs, rev, inp=inp)
    try:
        return inp("\nRender now with these choices? [Y/n] ").strip().lower() not in ("n", "no")
    except EOFError:
        return True


def main(argv=None):
    args = parse_args(argv)
    if args.xp_check:
        if botlogs is None:
            raise RuntimeError("den_botlogs.py isn't next to this script.")
        db = open_db(args.db)
        botlogs.refresh_bot_state(db, int(meta_get(db, "guild") or args.guild or 0))
        botlogs.xp_check(db, int(meta_get(db, "year", args.year)), ZoneInfo(args.tz))
        db.close()
        return
    if args.word_report:
        db = open_db(args.db)
        word_report(db, people=args.word_people, rev=den_review.load(args, args.db))
        db.close()
        return
    args.out.mkdir(parents=True, exist_ok=True)
    db = open_db(args.db)
    if not args.render_only:
        load_strings(args.lang, args.tone)  # translate first: better to fail now than after a long crawl
        if discord is None:
            raise RuntimeError("discord.py isn't installed. Run: pip install discord.py   (or use --render-only)")
        if not args.guild:
            raise RuntimeError("--guild is required to crawl.")
        have = meta_get(db, "year")
        if have and int(have) != args.year:
            raise RuntimeError(f"{args.db} holds {have} data; use a different --db for {args.year}.")
        token = os.environ.get("DISCORD_TOKEN") or getpass.getpass("Discord bot token: ").strip()
        tz = ZoneInfo(args.tz)
        intents = discord.Intents.default()
        intents.message_content = True
        intents.members = True
        client = discord.Client(intents=intents)
        started, cancelled = [], []

        @client.event
        async def on_ready():
            if started:
                return
            started.append(1)
            try:
                guild = client.get_guild(args.guild)
                if guild is None:
                    print(f"The bot isn't in server {args.guild}. Invite it first.", flush=True)
                elif await crawl(client, guild, args, db, tz) is False:
                    cancelled.append(1)
                else:
                    print("Saving avatars, icon and hall-of-fame pictures...", flush=True)
                    gem = [(f":{e.name}:", e.id, e.animated) for e in guild.emojis]
                    await asyncio.to_thread(fetch_assets, db, args.out, args, gem)
            except Exception:  # noqa: BLE001
                traceback.print_exc()
            finally:
                await client.close()

        t0 = time.time()
        client.run(token, log_handler=None)
        if cancelled:
            db.close()
            return
        print(f"Crawl finished in {time.time() - t0:.0f}s.", flush=True)
    if args.review and not review_cli(db, args):
        db.close()
        return
    render(db, args)
    db.close()


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as e:
        sys.exit(str(e))

