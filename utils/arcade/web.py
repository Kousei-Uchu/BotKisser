"""Vercel entry point (deployed as api/index.py)."""
import os, sys, json, time, asyncio, threading, secrets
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

def debrief_record():
    rec = load("debrief")
    if rec.get("pages") is None:
        raise web.HTTPNotFound(text="Nothing here yet")
    base = f"/debrief/{rec['base']}" if rec.get("base") else "/debrief"  # only an "open" reply ever names this folder
    now, release = int(time.time() * 1000), release_ms(rec)
    return rec, base, now, release, release is None or now >= release

def countdown(b):
    """No sign-in: for the countdown page opened in an ordinary browser. ?debug=<key> skips the wait.
    It only ever leads to the server story; personal pages need the Discord sign-in."""
    rec, base, now, release, is_open = debrief_record()
    given, key = str(b.get("debug") or ""), rec.get("debug_key") or ""
    if is_open or (key and secrets.compare_digest(given.encode(), key.encode())):
        return web.json_response({"url": f"{base}/index.html", "now": now})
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
                "client_id": os.environ["DISCORD_APP_ID"], "client_secret": os.environ["CLIENT_SECRET"],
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
    return web.json_response({"session": key, "access_token": token, "game": slug, "mode": mode})

async def route(method, path, body):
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
    if method == "POST" and path == "/api/countdown":
        return countdown(body)
    if method == "POST" and path == "/api/debrief":
        key = str(body.get("session"))
        s = game.sessions.get(key)
        game.sessions.local.pop(key, None)
        if not s:
            raise web.HTTPUnauthorized(text="Reopen the Activity")
        game.sessions[key] = s  # the countdown asks every minute: keep this sign-in from expiring under it
        rec, base, now, release, is_open = debrief_record()
        debug = s.get("mode") == "debug" and s["uid"] in rec.get("debug_ids", [])
        if not (is_open or debug):  # the countdown page, and nothing about what is behind it
            return web.json_response({"teaser": True, "url": "/debrief/teaser.html", "release": release, "now": now})
        tok = rec["pages"].get(s["uid"])  # no page (joined since the last render): server debrief only
        return web.json_response({"url": f"{base}/u/{tok}.html?guided" if tok else f"{base}/index.html?guided", "now": now})
    if method == "POST" and path.startswith("/api/"):
        t0, arrived, st = time.perf_counter(), time.time(), dict(db=0.0, n=0, llm=0.0)
        stats.set(st)
        key = str(body.get("session"))
        s = game.sessions.get(key)
        if not s:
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
            r = asyncio.run_coroutine_threadsafe(route(self.command, path, body), loop).result()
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
