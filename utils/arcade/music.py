"""Music state (Redis-backed), shared by the bot cog and the web panel.

The panel only writes to the store; the bot (cogs/music.py) does the playing.
"""
import base64
import json
import re
import secrets
import time
import urllib.parse
import urllib.request

from utils.arcade.store import cmd

KEY_QUEUE = "music:queue"      # list of json items
KEY_NOW = "music:now"          # json item
KEY_STATE = "music:state"      # json {voice_channel_id, guild_id, updated_at}
KEY_PAUSE = "music:pause"      # "1" while paused
KEY_SKIP = "music:skip"        # set to ask the bot to skip
KEY_ERROR = "music:error"      # last playback problem, shown in the panel for a short while
KEY_HISTORY = "music:history"
KEY_PREV = "music:prev"
QUEUE_LIMIT = 200

SPOTIFY_RE = re.compile(r"https?://open\.spotify\.com/(?:intl-[a-z]+/)?(track|album|playlist|artist)/([A-Za-z0-9]+)")
# yt-dlp will fetch almost any address, including ones on the Pi's own network, so only these are accepted
ALLOWED_HOSTS = ("youtube.com", "youtu.be", "open.spotify.com", "soundcloud.com", "bandcamp.com")


def _jget(key, default=None):
    raw = cmd("GET", key)
    if not raw:
        return default
    try:
        return json.loads(raw)
    except ValueError:
        return default


def parse_spotify_url(url: str):
    m = SPOTIFY_RE.search(url or "")
    if not m:
        return None
    return {"type": m.group(1), "id": m.group(2), "url": f"https://open.spotify.com/{m.group(1)}/{m.group(2)}"}


def allowed_url(url: str) -> bool:
    try:
        parts = urllib.parse.urlsplit(url)
        host = (parts.hostname or "").lower()
    except ValueError:
        return False
    return parts.scheme in ("http", "https") and any(host == h or host.endswith("." + h) for h in ALLOWED_HOSTS)


def get_state():
    st = _jget(KEY_STATE, {}) or {}
    st.setdefault("repeat", "off")
    st.setdefault("shuffle", False)
    return st


def set_state(**patch):
    st = get_state()
    st.update(patch)
    st["updated_at"] = int(time.time())
    cmd("SET", KEY_STATE, json.dumps(st))
    return st


def get_queue():
    out = []
    for raw in cmd("LRANGE", KEY_QUEUE, 0, QUEUE_LIMIT - 1) or []:
        try:
            out.append(json.loads(raw))
        except ValueError:
            pass
    return out


def queue_length() -> int:
    return int(cmd("LLEN", KEY_QUEUE) or 0)


def push_items(items):
    if items:
        cmd("RPUSH", KEY_QUEUE, *[json.dumps(i) for i in items])


def push_front(items):
    if items:  # LPUSH reverses its arguments
        cmd("LPUSH", KEY_QUEUE, *[json.dumps(i) for i in reversed(items)])


def pop_next():
    raw = cmd("LPOP", KEY_QUEUE)
    if not raw:
        return None
    try:
        return json.loads(raw)
    except ValueError:
        return None


def queue_clear():
    cmd("DEL", KEY_QUEUE)


def queue_remove(item_id: str) -> bool:
    """Remove by id, so a track finishing in the meantime can't shift which one is removed."""
    for raw in cmd("LRANGE", KEY_QUEUE, 0, QUEUE_LIMIT - 1) or []:
        try:
            if json.loads(raw).get("id") == item_id:
                return bool(cmd("LREM", KEY_QUEUE, 1, raw))
        except ValueError:
            pass
    return False


def set_now(item):
    if item is None:
        cmd("DEL", KEY_NOW)
    else:
        cmd("SET", KEY_NOW, json.dumps(item))


def set_paused(paused: bool):
    cmd("SET", KEY_PAUSE, "1" if paused else "0")
    # keep the panel's progress bar honest: paused time doesn't count
    now = _jget(KEY_NOW)
    if not now:
        return
    if paused and not now.get("paused_at"):
        now["paused_at"] = time.time()
    elif not paused and now.get("paused_at"):
        now["started_at"] = now.get("started_at", 0) + time.time() - now.pop("paused_at")
    else:
        return
    set_now(now)


def request_skip():
    set_paused(False)
    cmd("SET", KEY_SKIP, "1", "EX", 30)  # expires, so a skip with nothing playing can't hit a later track


def set_error(message: str):
    cmd("SET", KEY_ERROR, message, "EX", 60)


def add_history(item):
    item = dict(item, played_at=int(time.time()))
    cmd("LPUSH", KEY_HISTORY, json.dumps(item))
    cmd("LTRIM", KEY_HISTORY, 0, 49)


def normalize_item(source_url: str, title: str = "", artist: str = "", requested_by: str = "", thumb: str = "",
                   duration: int = 0, kind: str = "track", **extra):
    return {
        "id": secrets.token_hex(6),
        "source_url": source_url,
        "title": title or source_url.removeprefix("ytsearch1:"),
        "artist": artist,
        "requested_by": requested_by,
        "thumb": thumb,
        "duration": duration,
        "kind": kind,
        "added_at": int(time.time()),
        **extra,
    }


def public_state():
    now, paused, error = cmd("MGET", KEY_NOW, KEY_PAUSE, KEY_ERROR)
    try:
        now = json.loads(now) if now else None
    except ValueError:
        now = None
    st = get_state()
    return {"ok": True, "now": now, "queue": get_queue(),
            "state": {"paused": paused == "1", "repeat": st.get("repeat", "off"), "shuffle": bool(st.get("shuffle"))},
            "error": error or "", "server_time": time.time()}


def fetch_spotify_oembed(spotify_url: str) -> dict:
    query = urllib.parse.urlencode({"url": spotify_url})
    req = urllib.request.Request(f"https://open.spotify.com/oembed?{query}", headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            data = json.loads(r.read().decode("utf-8"))
    except Exception:
        return {}
    return {"title": data.get("title") or "", "artist": data.get("author_name") or "", "thumb": data.get("thumbnail_url") or ""}


def resolve_spotify_tracks(url: str) -> list:
    try:
        from utils.music.spotify import SpotifyClient
        return [t.to_item() for t in SpotifyClient().resolve_url(url)]
    except Exception:
        return []


def resolve_add(query: str, requested_by: str = "", requested_by_name: str = "") -> list:
    """Turn a link or search text into queue items, add them and return them. Raises ValueError with a message
    fit to show the person."""
    query = (query or "").strip()[:500]
    if not query:
        raise ValueError("Type a song name or paste a link.")
    who = {"requested_by": requested_by, "requested_by_name": requested_by_name}
    room = QUEUE_LIMIT - queue_length()
    if room <= 0:
        raise ValueError("The queue is full.")
    sp = parse_spotify_url(query)
    if sp:
        tracks = resolve_spotify_tracks(sp["url"])
        if tracks:
            items = [normalize_item(**{**t, **who}) for t in tracks[:room]]
        elif sp["type"] == "track":
            meta = fetch_spotify_oembed(sp["url"])
            items = [normalize_item(sp["url"], kind="track", **who, **meta)]
        else:
            raise ValueError(f"Couldn't read that Spotify {sp['type']}. Try again, or add the songs one at a time.")
    elif query.lower().startswith(("http://", "https://")):
        if not allowed_url(query):
            raise ValueError("Only YouTube, Spotify, SoundCloud and Bandcamp links work.")
        items = [normalize_item(query, kind="url", **who)]
    else:
        items = [normalize_item("ytsearch1:" + query, title=query, kind="search", **who)]
    push_items(items)
    return items


ART_HOSTS = ("ytimg.com", "ggpht.com", "googleusercontent.com", "scdn.co", "spotifycdn.com", "sndcdn.com", "bcbits.com")


def _art_host(url: str) -> bool:
    parts = urllib.parse.urlsplit(url)
    host = parts.hostname or ""
    return parts.scheme == "https" and any(host == h or host.endswith("." + h) for h in ART_HOSTS)


def cover_art(url: str) -> str:
    """The current cover as a data: URL, because the Activity can't load images from other sites."""
    try:
        if not _art_host(url):
            return ""
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=6) as r:
            kind = r.headers.get_content_type()
            data = r.read(1_500_001)
            if not _art_host(r.geturl()) or kind not in ("image/jpeg", "image/png", "image/webp") or len(data) > 1_500_000:
                return ""
    except (OSError, ValueError):
        return ""
    return f"data:{kind};base64," + base64.b64encode(data).decode()


def queue_shuffle():
    items = get_queue()
    if len(items) < 2:
        return items
    import random
    random.shuffle(items)
    queue_clear()
    push_items(items)
    return items


def request_prev():
    # Ask bot to go to previous track
    cmd("SET", "music:prev", "1", "EX", 30)


def handle(action: str, body: dict, uid: str = ""):
    if action == "search":
        q = str(body.get("q") or body.get("query") or "").strip()[:100]
        if len(q) < 2:
            return {"ok": True, "results": []}
        try:
            from utils.music.spotify import search_spotify_tracks
            results = search_spotify_tracks(q, limit=8)
        except Exception:
            results = []
        out = []
        for t in results:
            out.append({
                "source_url": t.get("source_url"),
                "title": t.get("title"),
                "artist": t.get("artist"),
                "thumb": t.get("thumb"),
                "duration": t.get("duration") or 0,
                "isrc": t.get("isrc") or "",
                "spotify_id": t.get("spotify_id") or "",
                "album": t.get("album") or "",
                "kind": "track",
            })
        return {"ok": True, "results": out}
    if action == "add":
        try:
            # allow adding a pre-resolved search result item (Spotify track metadata)
            item = body.get("item")
            if isinstance(item, dict) and item.get("source_url"):
                room = QUEUE_LIMIT - queue_length()
                if room <= 0:
                    raise ValueError("The queue is full.")
                it = normalize_item(
                    str(item.get("source_url") or ""),
                    title=str(item.get("title") or ""),
                    artist=str(item.get("artist") or ""),
                    requested_by=uid,
                    thumb=str(item.get("thumb") or ""),
                    duration=int(item.get("duration") or 0),
                    kind=str(item.get("kind") or "track"),
                    isrc=str(item.get("isrc") or ""),
                    spotify_id=str(item.get("spotify_id") or ""),
                    album=str(item.get("album") or ""),
                )
                push_items([it])
                items = [it]
            else:
                items = resolve_add(str(body.get("url") or ""), requested_by=uid)
        except ValueError as e:
            return {"ok": False, "error": str(e)}
        return {"ok": True, "added": len(items), "title": items[0]["title"], "state": public_state()}
    if action in ("art", "levels"):  # only ever about the track that's playing
        now = _jget(KEY_NOW) or {}
        value = (cover_art(str(now.get("thumb") or "")) if action == "art"
                 else cmd("GET", f"music:levels:{now.get('id')}") or "")
        return {"ok": True, "id": now.get("id"), action: value}
    if action == "skip":
        request_skip()
    elif action == "prev":
        request_prev()
    elif action in ("pause", "resume"):
        set_paused(action == "pause")
    elif action == "clear":
        queue_clear()
    elif action == "remove":
        queue_remove(str(body.get("id") or ""))
    elif action == "shuffle":
        queue_shuffle()
        set_state(shuffle=True)
    elif action == "unshuffle":
        set_state(shuffle=False)
    elif action == "repeat":
        mode = str(body.get("mode") or "").strip().lower()
        if mode not in ("off", "all", "one"):
            cur = get_state().get("repeat", "off")
            mode = {"off": "all", "all": "one", "one": "off"}.get(cur, "off")
        set_state(repeat=mode)
    elif action != "state":
        return {"ok": False, "error": "Unknown action"}
    return public_state()
