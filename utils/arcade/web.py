"""Vercel entry point (deployed as api/index.py)."""
import os, sys, json, time, asyncio, threading, secrets, hmac, hashlib, base64
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from datetime import datetime
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)
import aiohttp
from aiohttp import web
from cogs import arcade
from utils.arcade.store import cmd, lock, stats
from utils.arcade.brain import load, save
from utils.arcade import winter
from utils.arcade import music

def release_ms(rec):
    """When the debrief unlocks, in epoch ms, or None if it is open. The configured time is Sydney wall-clock
    time; it is compared with this server's clock, so changing a phone's clock gets nobody in early."""
    raw = rec.get("release")
    if not raw:
        return None
    d = datetime.fromisoformat(raw)
    if d.tzinfo is None:
        d = d.replace(tzinfo=ZoneInfo("Australia/Sydney"))
    return int(d.timestamp() * 1000)

DENMATE_ROLE_ID = str(os.environ.get("DEN_MEMBER_ROLE_ID") or os.environ.get("WIKI_MEMBER_ROLE_ID") or "1388159784221413472")
SITE_SESSION_COOKIE = "den_wiki_session"


def _b64url_decode(s: str) -> bytes:
    s = str(s or "")
    return base64.urlsafe_b64decode(s + ("=" * (-len(s) % 4)))


def _verify_site_session(token: str | None) -> dict | None:
    secret = os.environ.get("WIKI_SESSION_SECRET") or os.environ.get("DISCORD_CLIENT_SECRET") or ""
    if not token or not secret or "." not in token:
        return None
    body, sig = token.split(".", 1)
    if not body or not sig:
        return None
    expected = base64.urlsafe_b64encode(hmac.new(secret.encode(), body.encode(), hashlib.sha256).digest()).decode().rstrip("=")
    if not hmac.compare_digest(sig, expected):
        # also accept padded form just in case
        expected2 = base64.urlsafe_b64encode(hmac.new(secret.encode(), body.encode(), hashlib.sha256).digest()).decode()
        if not hmac.compare_digest(sig, expected2):
            return None
    try:
        data = json.loads(_b64url_decode(body).decode("utf-8"))
    except Exception:
        return None
    if not isinstance(data, dict) or not data.get("id") or not data.get("iat"):
        return None
    if time.time() * 1000 - float(data.get("iat", 0)) > 14 * 24 * 60 * 60 * 1000:
        return None
    return data


def _get_cookie(headers: dict, name: str) -> str | None:
    raw = headers.get("Cookie") or headers.get("cookie") or ""
    for part in str(raw).split(";"):
        part = part.strip()
        if not part or "=" not in part:
            continue
        k, v = part.split("=", 1)
        if k.strip() == name:
            return v.strip()
    return None


def _site_user(headers: dict) -> dict | None:
    user = _verify_site_session(_get_cookie(headers, SITE_SESSION_COOKIE))
    if not user or not user.get("guildMember"):
        return None
    roles = {str(r) for r in (user.get("roles") or [])}
    level = str(user.get("permissionLevel") or "")
    if DENMATE_ROLE_ID in roles or level in {"Admin", "Aspen Only", "Mod", "Helper"}:
        return user
    return None


def debrief_record():
    rec = load("debrief")
    if rec.get("pages") is None:
        raise web.HTTPNotFound(text="Nothing here yet")
    base = f"/debrief/{rec['base']}" if rec.get("base") else "/debrief"  # only an "open" reply ever names this folder
    now, release = int(time.time() * 1000), release_ms(rec)
    return rec, base, now, release, release is None or now >= release

PROGRESS_UPDATE_LUA = """
local raw = redis.call('GET', KEYS[1])
local record = raw and cjson.decode(raw) or {}
local current = record[ARGV[1]] or {}
local slide = tonumber(ARGV[2])
local total = tonumber(ARGV[3])
local old_slide = tonumber(current.slide) or 0
if tonumber(current.total) ~= total then old_slide = current.completed and total or 0 end
if old_slide > slide then slide = old_slide end
if slide > total then slide = total end
local updated_at = tonumber(ARGV[4])
record[ARGV[1]] = {slide=slide, total=total, completed=(slide >= total), updated_at=updated_at}
record.updated_at = updated_at
redis.call('SET', KEYS[1], cjson.encode(record))
redis.call('SADD', KEYS[2], ARGV[5])
redis.call('SADD', KEYS[3], ARGV[6])
return slide
"""

def progress_user(page):
    """Each member's page name is already secret and theirs alone, so it says who is reading."""
    pages = debrief_record()[0].get("pages") or {}
    uid = next((u for u, t in pages.items() if t == page), None)
    if not uid:
        raise web.HTTPUnauthorized(text="Unknown debrief page")
    return uid

def bounded_progress_int(value, label, low, high):
    if isinstance(value, bool) or not str(value).isdigit():
        raise web.HTTPBadRequest(text=f"Debrief progress {label} is invalid")
    number = int(value)
    if not low <= number <= high:
        raise web.HTTPBadRequest(text=f"Debrief progress {label} is out of range")
    return number

def reload_token():
    return load("debrief_reload") or ""

def reload_check(b):
    key = str(b.get("session"))
    s = game.sessions.get(key)
    game.sessions.local.pop(key, None)
    if not s:
        raise web.HTTPUnauthorized(text="Reopen the Activity")
    cmd("EXPIRE", f"sess:{key}", 86400)
    token = (b.get("soft") and reload_token()) or str(b.get("seen") or "")  # an expired refresh must not reload anyone
    return web.json_response({"reload": token})

def countdown(b):
    """No sign-in: for the countdown page opened in an ordinary browser. ?debug=<key> skips the wait.
    It only ever leads to the personal debrief resolver (never the server-only debrief)."""
    rec, base, now, release, is_open = debrief_record()
    given, key = str(b.get("debug") or ""), rec.get("debug_key") or ""
    if key and secrets.compare_digest(given.encode(), key.encode()):
        return web.json_response({"url": "/debrief", "now": now})
    if winter.gate_on(rec):
        raise web.HTTPForbidden(text="Open this from the Den Activity")
    if is_open:
        return web.json_response({"url": "/debrief", "now": now})
    return web.json_response({"release": release, "now": now})

async def no_refill(*args):  # the Pi restocks questions
    pass
arcade.refill = no_refill

class Bot:
    application_id = int(os.environ["DISCORD_APP_ID"])

class Game(arcade.Arcade):
    async def announce(self, s, slug):
        if s.get("archive"):  # past days are never posted
            return
        cmd("RPUSH", "queue", json.dumps({"guild": s["guild"], "channel": s["channel"], "day": s["day"], "slug": slug}))

game = Game(Bot())

class Req:
    def __init__(self, body, action):
        self.body, self.match_info = body, {"action": action}
    async def json(self):
        return self.body

async def login(b):
    async with aiohttp.ClientSession() as http:
        async with http.post("https://discord.com/api/oauth2/token", data={
                "client_id": os.environ["DISCORD_APP_ID"], "client_secret": os.environ["DISCORD_CLIENT_SECRET"],
                "grant_type": "authorization_code", "code": b["code"]}) as r:
            token = (await r.json()).get("access_token")
        auth = {"Authorization": f"Bearer {token}"}
        async with http.get("https://discord.com/api/users/@me", headers=auth) as r:
            if r.status != 200:
                raise web.HTTPUnauthorized(text="Discord sign-in failed")
            me = await r.json()
            uid = me["id"]
        async with http.get("https://discord.com/api/users/@me/guilds", headers=auth) as r:
            guilds = [g["id"] for g in await r.json()] if r.status == 200 else []
    home = os.environ["ARCADE_SERVER_ID"]
    if b.get("guild") != home:
        raise web.HTTPForbidden(text=f"Opened in server {b.get('guild')}, but ARCADE_SERVER_ID is {home!r}")
    if home not in guilds:
        raise web.HTTPForbidden(text="Server ID matches, but Discord did not share your server list")
    async with lock("names"):
        names = load("names")
        names[uid] = me.get("global_name") or me["username"]
        save("names", names)
        avatars = load("avatars")
        avatars[uid] = me.get("avatar") or ""
        save("avatars", avatars)
    slug, mode = game.pending.get(uid) or ("", "daily")
    cmd("DEL", f"pending:{uid}")  # so the App Launcher opens the lobby next time
    key = secrets.token_urlsafe(24)
    game.sessions[key] = dict(uid=uid, guild=int(home), channel=int(b["channel"]), slug=slug, mode=mode)
    return web.json_response({"session": key, "access_token": token, "game": slug, "mode": mode,
                              "reload": reload_token()})

async def route(method, path, body, headers=None):
    headers = headers or {}
    if method == "GET" and path == "/":
        return await game.shell(None)
    if method == "GET" and path.startswith("/game/") and path[6:] in arcade.games():
        text, skin = Path(f"games/{path[6:]}.html").read_text(), Path(f"games/{path[6:]}.css")
        if skin.exists():  # per-game colours and layout
            text += f"<style>{skin.read_text()}</style>"
        amb = Path("games/ambient.js")
        if amb.exists():  # the moving background every game shares
            text += f"<script>{amb.read_text()}</script>"
        return web.Response(text=text, content_type="text/html")
    if method == "POST" and path == "/api/login":
        return await login(body)
    if method == "POST" and path == "/api/debrief/reload":
        return reload_check(body)
    if method == "POST" and path == "/api/countdown":
        return countdown(body)
    if method == "POST" and path == "/api/debrief/progress":
        uid, personal_allowed = progress_user(body.get("page")), True
        year = bounded_progress_int(body.get("year"), "year", 2020, 2100)
        slide = bounded_progress_int(body.get("slide"), "slide", 1, 1000)
        total = bounded_progress_int(body.get("total"), "total", 1, 1000)
        if slide > total:
            raise web.HTTPBadRequest(text="Debrief progress slide exceeds the page length")
        view = body.get("view")
        if view not in {"server", "personal"}:
            raise web.HTTPBadRequest(text="Debrief progress view is invalid")

        if view == "personal" and not personal_allowed:
            raise web.HTTPForbidden(text="This member does not have a personal debrief page")

        key = f"debrief:p:{year}:{uid}"
        cmd(
            "EVAL",
            PROGRESS_UPDATE_LUA,
            3,
            key,
            f"debrief:members:{year}",
            "debrief:years",
            view,
            slide,
            total,
            int(time.time()),
            uid,
            year,
        )
        return web.json_response({"ok": True})
    if method == "GET" and path == "/winter":
        return web.Response(text=Path("winter/hearthwild.html").read_text(encoding="utf-8"), content_type="text/html")
    if method == "POST" and path.startswith("/api/winter/"):
        key = str(body.get("session"))
        s = game.sessions.get(key) if key else None
        site_user = _site_user(headers)
        uid = None
        demo = False
        if s:
            game.sessions.local.pop(key, None)
            game.sessions[key] = s
            uid = str(s.get("uid") or "")
            rec, _, _, _, is_open = debrief_record()
            # Demo/debug mode only for Discord Activity testers, never for website users.
            demo = s.get("mode") == "debug" and uid in rec.get("debug_ids", [])
        elif site_user:
            uid = str(site_user.get("id") or "")
            rec, _, _, _, is_open = debrief_record()
            demo = False
        else:
            raise web.HTTPUnauthorized(text="Sign in required")
        out = winter.handle(path[12:], body, rec, uid, demo)
        if path == "/api/winter/state":
            if not demo:
                cmd("SADD", "ws:members", str(uid))
            out["open"] = is_open
        return web.json_response(out)
    if method == "GET" and path == "/time/nye-tracker":
        return web.Response(text=Path("time/nye-tracker.html").read_text(encoding="utf-8"), content_type="text/html")
    if method == "GET" and path == "/music":
        return web.Response(text=Path("music/player.html").read_text(encoding="utf-8"), content_type="text/html")
    if method == "POST" and path.startswith("/api/music/"):
        action = path[len("/api/music/"):]
        key = str(body.get("session") or "")
        s = game.sessions.get(key) if key else None
        site_user = _site_user(headers)
        if s:
            game.sessions.local.pop(key, None)
            game.sessions[key] = s
            if action == "link":  # a browser link for this listener, good for 7 days
                new = secrets.token_urlsafe(24)
                cmd("SET", f"music:token:{new}", str(s.get("uid")), "EX", 60 * 60 * 24 * 7)
                host = os.environ.get("ARCADE_HOST") or os.environ.get("VERCEL_PROJECT_PRODUCTION_URL")
                if not host:
                    return web.json_response({"ok": False, "error": "Run /music_panel for a browser link."})
                return web.json_response({"ok": True, "url": f"https://{host}/music#token={new}"})
            out = await asyncio.to_thread(music.handle, action, body, str(s.get("uid") or ""))
            return web.json_response(out)
        token = str(body.get("token") or body.get("key") or "")
        uid = None
        if token:
            uid = cmd("GET", f"music:token:{token}")
        if not uid and site_user:
            uid = str(site_user.get("id") or "")
            # website users: auto-generate/use a token when asked, or just act as the signed-in user
            if action == "bootstrap" or action == "link":
                new = secrets.token_urlsafe(24)
                cmd("SET", f"music:token:{new}", uid, "EX", 60 * 60 * 24 * 7)
                return web.json_response({"ok": True, "token": new, "uid": uid})
        if uid:
            out = await asyncio.to_thread(music.handle, action, body, str(uid))
            return web.json_response(out)
        return web.json_response({"ok": False, "error": "This link has expired. Run /music_panel for a new one."}, status=401)
    if method == "POST" and path == "/api/debrief":
        key = str(body.get("session"))
        s = game.sessions.get(key)
        game.sessions.local.pop(key, None)
        if not s:
            raise web.HTTPUnauthorized(text="Reopen the Activity")
        game.sessions[key] = s  # the countdown asks every minute: keep this sign-in from expiring under it
        rec, base, now, release, is_open = debrief_record()
        mode = str(s.get("mode") or "")
        is_tester = s["uid"] in rec.get("debug_ids", [])
        view = mode[5:] if mode.startswith("view:") and mode[5:].isdigit() else None  # /debrief member:
        if view and not is_tester:
            raise web.HTTPForbidden(text="Viewing another member's debrief is for testers: add your ID to debrief.debug_user_ids, then run deploy --release")
        debug = (mode == "debug" or view is not None) and is_tester
        tester = debug and (body.get("go") == "debrief" or view is not None)  # viewing a member skips the Hearthwild gate
        if winter.gate_on(rec) and not tester:
            if body.get("go") != "countdown" or not winter.is_done(s["uid"], debug):
                return web.json_response({"winter": True, "url": "/winter", "now": now})
            if not is_open:
                return web.json_response({"teaser": True, "url": "/debrief/teaser.html", "release": release, "now": now})
        if not (is_open or debug):  # the countdown page, and nothing about what is behind it
            return web.json_response({"teaser": True, "url": "/debrief/teaser.html", "release": release, "now": now})
        tok = rec["pages"].get(view or s["uid"])  # no personal page: never show the server-only debrief
        if not tok:
            return web.json_response({"url": "/debrief/no-debrief.html", "now": now})
        url = f"{base}/u/{tok}.html"
        track = "&preview" if debug or view else ""
        return web.json_response({"url": f"{url}?guided{track}", "now": now})
    if method == "POST" and path == "/api/websession":
        site_user = _site_user(headers)
        if not site_user:
            raise web.HTTPUnauthorized(text="Sign in required")
        slug = str(body.get("slug") or "").strip()
        if slug not in arcade.games():
            raise web.HTTPBadRequest(text="Unknown game")
        uid = str(site_user.get("id") or "")
        key = secrets.token_urlsafe(24)
        home = os.environ.get("ARCADE_SERVER_ID") or "1071601574616498248"
        game.sessions[key] = dict(uid=uid, guild=int(home), channel=0, slug=slug, mode="web")
        return web.json_response({"session": key, "uid": uid, "slug": slug})

    if method == "POST" and path.startswith("/api/"):
        t0, arrived, st = time.perf_counter(), time.time(), dict(db=0.0, n=0, llm=0.0)
        stats.set(st)
        key = str(body.get("session"))
        s = game.sessions.get(key)
        if not s:
            # Allow cookie-authenticated website users to recover by creating a web session when slug is provided.
            site_user = _site_user(headers)
            slug = str(body.get("slug") or "").strip()
            if site_user and slug in arcade.games():
                uid = str(site_user.get("id") or "")
                home = os.environ.get("ARCADE_SERVER_ID") or "1071601574616498248"
                key = secrets.token_urlsafe(24)
                s = dict(uid=uid, guild=int(home), channel=0, slug=slug, mode="web")
                game.sessions[key] = s
            else:
                raise web.HTTPUnauthorized(text="Reopen the Activity")
        ruling = await game.prepare(s, body, path[5:])
        t1 = time.perf_counter()
        async with lock(s["slug"]):
            t2 = time.perf_counter()
            req = Req(body, path[5:])
            req.arrived, req.ruling = arrived, ruling
            response = await game.api(req)
        game.sessions[key] = game.sessions.local.pop(key)
        t3 = time.perf_counter()
        ms = lambda x: f"{x * 1000:.0f}ms"
        print(f"timing {s['slug']}/{path[5:]} total={ms(t3 - t0)} before_lock={ms(t1 - t0)} lock_wait={ms(t2 - t1)} "
              f"held={ms(t3 - t2)} db={st['n']}x/{st['db']:.0f}ms model={st['llm']:.0f}ms")
        return response
    raise web.HTTPNotFound(text="Not found")

loop = asyncio.new_event_loop()
threading.Thread(target=loop.run_forever, daemon=True).start()

class handler(BaseHTTPRequestHandler):
    def serve(self):
        url = urlsplit(self.path)
        path = parse_qs(url.query).get("p", [url.path])[0]
        try:
            size = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(size)) if 0 < size < 10000 else {}
            headers = {k: v for k, v in self.headers.items()}
            r = asyncio.run_coroutine_threadsafe(
                route(self.command, path, body, headers), loop
            ).result()
            status, text, kind = r.status, r.text, r.content_type
        except web.HTTPException as e:
            status, text, kind = e.status, e.text, "text/plain"
        except Exception as e:
            print("Request failed:", repr(e))
            status, text, kind = 500, "Something went wrong", "text/plain"
        self.send_response(status)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(text.encode())
    do_GET = do_POST = serve
