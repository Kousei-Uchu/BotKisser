"""Upstash Redis over HTTPS, shared by the Pi and Vercel."""
import os, json, time, secrets, asyncio, contextlib, contextvars, urllib.error, urllib.request
cache = {}
stats = contextvars.ContextVar("stats", default=None)

def _cmd(*args):
    url = os.environ["UPSTASH_REDIS_REST_URL"].strip()
    token = os.environ["UPSTASH_REDIS_REST_TOKEN"].strip()
    data = json.dumps([str(a) for a in args]).encode()
    req = urllib.request.Request(url, data=data, headers={"Authorization": "Bearer " + token})
    try:
        response = urllib.request.urlopen(req, timeout=8)
    except urllib.error.URLError as e:
        # a handshake that timed out never sent the command, so it is safe to send again
        if "handshake" not in str(e.reason):
            raise
        response = urllib.request.urlopen(req, timeout=8)
    with response as r:
        return json.load(r)["result"]

def cmd(*args):
    t = time.perf_counter()
    try:
        return _cmd(*args)
    finally:
        st = stats.get()
        if st is not None:
            st["n"] += 1
            st["db"] += (time.perf_counter() - t) * 1000

def listen(channel, callback, stopped):
    """Call callback for every message published on channel, until stopped is set. Blocks: run in a thread."""
    while not stopped.is_set():
        try:
            req = urllib.request.Request(f'{os.environ["UPSTASH_REDIS_REST_URL"].rstrip("/")}/subscribe/{channel}',
                                         headers={"Authorization": f'Bearer {os.environ["UPSTASH_REDIS_REST_TOKEN"]}',
                                                  "Accept": "text/event-stream"})
            with urllib.request.urlopen(req, timeout=300) as r:
                for line in r:
                    if stopped.is_set():
                        return
                    if line.startswith(b"data: message"):
                        callback()
        except Exception:  # quiet or dropped: polling still works while this reconnects
            stopped.wait(2)


def load(name):
    if name in cache:
        return cache[name]
    raw = cmd("GET", "arc:" + name)
    obj = json.loads(raw) if raw else {}
    if name == "wordlist" and obj:  # large and never changes
        cache[name] = obj
    return obj

def save(name, obj):
    cmd("SET", "arc:" + name, json.dumps(obj))

class Expiring:
    def __init__(self, prefix, ttl):
        self.prefix, self.ttl, self.local = prefix, ttl, {}
    def __setitem__(self, key, value):
        cmd("SET", f"{self.prefix}:{key}", json.dumps(value), "EX", self.ttl)
    def get(self, key, default=None):
        raw = cmd("GET", f"{self.prefix}:{key}")
        if not raw:
            return default
        self.local[key] = json.loads(raw)
        return self.local[key]

@contextlib.asynccontextmanager
async def lock(name):
    token = secrets.token_hex(8)
    while not cmd("SET", "lock:" + name, token, "NX", "EX", 90):
        await asyncio.sleep(0.3)
    try:
        yield
    finally:
        if cmd("GET", "lock:" + name) == token:
            cmd("DEL", "lock:" + name)
