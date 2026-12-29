"""Music player state (Redis-backed). Controlled by arcade activity, played by bot cog."""
import json, time, re
from utils.arcade.store import cmd, lock

KEY_QUEUE = "music:queue"      # list of json items
KEY_NOW = "music:now"          # json item
KEY_STATE = "music:state"      # json {paused, volume, voice_channel_id, guild_id, updated_at}
KEY_HISTORY = "music:history"  # list

def _jget(key, default=None):
    raw = cmd("GET", key)
    if not raw:
        return default
    try:
        return json.loads(raw)
    except Exception:
        return default

def _jset(key, value):
    cmd("SET", key, json.dumps(value))

def get_state():
    st = _jget(KEY_STATE, {}) or {}
    st.setdefault("paused", False)
    st.setdefault("volume", 100)
    st.setdefault("voice_channel_id", None)
    st.setdefault("guild_id", None)
    return st

def set_state(**patch):
    st = get_state()
    st.update(patch)
    st["updated_at"] = int(time.time())
    _jset(KEY_STATE, st)
    return st

def get_queue():
    raw = cmd("LRANGE", KEY_QUEUE, 0, 199) or []
    out = []
    for item in raw:
        try:
            out.append(json.loads(item))
        except Exception:
            pass
    return out

def queue_push(item):
    cmd("RPUSH", KEY_QUEUE, json.dumps(item))
    return item

def queue_pop_next():
    raw = cmd("LPOP", KEY_QUEUE)
    if not raw:
        return None
    try:
        return json.loads(raw)
    except Exception:
        return None

def queue_clear():
    cmd("DEL", KEY_QUEUE)

def queue_remove(index):
    # simple: rebuild list (small queue)
    items = get_queue()
    if 0 <= index < len(items):
        removed = items.pop(index)
        queue_clear()
        for it in items:
            cmd("RPUSH", KEY_QUEUE, json.dumps(it))
        return removed
    return None

def now_playing():
    return _jget(KEY_NOW)

def set_now(item):
    if item is None:
        cmd("DEL", KEY_NOW)
    else:
        _jset(KEY_NOW, item)
    return item

def add_history(item):
    item = dict(item)
    item["played_at"] = int(time.time())
    cmd("LPUSH", KEY_HISTORY, json.dumps(item))
    cmd("LTRIM", KEY_HISTORY, 0, 49)

SPOTIFY_RE = re.compile(r"https?://open\.spotify\.com/(track|album|playlist|artist)/([A-Za-z0-9]+)")

def parse_spotify_url(url: str):
    m = SPOTIFY_RE.search(url or "")
    if not m:
        return None
    return {"type": m.group(1), "id": m.group(2), "url": m.group(0)}

def normalize_item(source_url: str, title: str = "", artist: str = "", requested_by: str = "", thumb: str = "", duration: int = 0, kind: str = "track"):
    return {
        "id": f"{int(time.time()*1000)}-{abs(hash(source_url))%100000}",
        "source_url": source_url,
        "title": title or source_url,
        "artist": artist,
        "requested_by": requested_by,
        "thumb": thumb,
        "duration": duration,
        "kind": kind,
        "added_at": int(time.time()),
    }

def public_state():
    return {
        "ok": True,
        "now": now_playing(),
        "queue": get_queue(),
        "state": get_state(),
    }

import urllib.request, urllib.parse

def fetch_spotify_oembed(spotify_url: str):
    try:
        q = urllib.parse.urlencode({"url": spotify_url})
        req = urllib.request.Request(
            f"https://open.spotify.com/oembed?{q}",
            headers={"User-Agent": "Mozilla/5.0"}
        )
        with urllib.request.urlopen(req, timeout=10) as r:
            data = json.loads(r.read().decode("utf-8"))
        # oembed returns title, author_name, thumbnail_url, etc.
        title = data.get("title") or ""
        author = data.get("author_name") or ""
        thumb = data.get("thumbnail_url") or ""
        return {"title": title, "artist": author, "thumb": thumb}
    except Exception:
        return None

def resolve_spotify_tracks(url: str):
    """Return list of track dicts from a Spotify URL (best effort)."""
    try:
        from utils.music.spotify import SpotifyClient
        client = SpotifyClient()
        tracks = client.resolve_url(url)
        return [tr.to_item() for tr in tracks]
    except Exception:
        return None

def resolve_add(url: str, requested_by: str = ""):
    url = (url or "").strip()
    sp = parse_spotify_url(url)
    if sp:
        # Try full Waveform-style Spotify metadata resolution.
        tracks = resolve_spotify_tracks(sp["url"])
        if tracks:
            items = []
            for t in tracks[:200]:  # safety cap
                item = normalize_item(
                    t.get("source_url") or sp["url"],
                    title=t.get("title") or "",
                    artist=t.get("artist") or "",
                    requested_by=requested_by,
                    thumb=t.get("thumb") or "",
                    duration=int(t.get("duration") or 0),
                    kind="track",
                )
                # keep useful spotify metadata
                item["spotify_id"] = t.get("spotify_id")
                item["isrc"] = t.get("isrc")
                item["album"] = t.get("album")
                queue_push(item)
                items.append(item)
            return items[0] if len(items) == 1 else {"kind": sp["type"], "count": len(items), "items": items[:5]}
        # Fallback to oEmbed
        meta = fetch_spotify_oembed(sp["url"]) or {}
        title = meta.get("title") or f"Spotify {sp['type']}"
        artist = meta.get("artist") or ""
        thumb = meta.get("thumb") or ""
        item = normalize_item(sp["url"], title=title, artist=artist, requested_by=requested_by, thumb=thumb, kind=sp["type"])
        queue_push(item)
        return item
    # plain URL or search text
    if url.startswith("http://") or url.startswith("https://"):
        item = normalize_item(url, title=url, requested_by=requested_by, kind="url")
        queue_push(item)
        return item
    # treat as search
    item = normalize_item("ytsearch1:" + url, title=url, requested_by=requested_by, kind="search")
    queue_push(item)
    return item

def handle(action: str, body: dict, uid: str = ""):
    if action == "state":
        return public_state()
    if action == "add":
        url = str(body.get("url") or "").strip()
        if not url:
            return {"ok": False, "error": "Missing url"}
        item = resolve_add(url, requested_by=uid)
        # wake bot
        cmd("SET", "music:wake", str(int(time.time())))
        return {"ok": True, "item": item, "state": public_state()}
    if action == "skip":
        cmd("SET", "music:skip", str(int(time.time())))
        return {"ok": True, "state": public_state()}
    if action == "pause":
        set_state(paused=True)
        cmd("SET", "music:pause", "1")
        return {"ok": True, "state": public_state()}
    if action == "resume":
        set_state(paused=False)
        cmd("SET", "music:pause", "0")
        return {"ok": True, "state": public_state()}
    if action == "clear":
        queue_clear()
        return {"ok": True, "state": public_state()}
    if action == "remove":
        idx = body.get("index")
        try:
            idx = int(idx)
        except Exception:
            return {"ok": False, "error": "Bad index"}
        removed = queue_remove(idx)
        return {"ok": True, "removed": removed, "state": public_state()}
    if action == "set_channel":
        cid = body.get("channel_id")
        gid = body.get("guild_id")
        set_state(voice_channel_id=str(cid) if cid else None, guild_id=str(gid) if gid else None)
        return {"ok": True, "state": public_state()}
    return {"ok": False, "error": "Unknown action"}
