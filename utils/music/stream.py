"""Serves downloaded songs to the Activity, so every listener plays them on their own device.

Discord only lets an Activity load public HTTPS addresses, so MUSIC_AUDIO_URL must point at this server
(for example through Tailscale Funnel). Without it the bot plays in the voice channel as before."""
import os
import re
from pathlib import Path

CACHE = Path("data/music_cache")
NAME = re.compile(r"[A-Za-z0-9_-]{20,}\.[a-z0-9]{2,5}")
LEAD = 2.0  # seconds every listener gets to load a song before it starts


def base_url() -> str:
    return os.getenv("MUSIC_AUDIO_URL", "").rstrip("/")


def enabled() -> bool:
    # iframe mode plays via YouTube IFrame API in the Activity (no audio tunnel needed)
    if os.getenv("MUSIC_ACTIVITY_MODE", "iframe") == "iframe":
        return os.getenv("MUSIC_OUTPUT", "activity") != "voice"
    return bool(base_url()) and os.getenv("MUSIC_OUTPUT", "activity") != "voice"


async def serve():
    from aiohttp import web

    async def song(request):
        name = request.match_info["name"]
        if not NAME.fullmatch(name) or not (CACHE / name).is_file():
            raise web.HTTPNotFound()
        return web.FileResponse(CACHE / name, headers={"Cache-Control": "private, max-age=3600",
                                                        "Access-Control-Allow-Origin": "*"})

    app = web.Application()
    app.router.add_get("/{name}", song)
    runner = web.AppRunner(app, access_log=None)
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", int(os.getenv("MUSIC_AUDIO_PORT", "8099"))).start()
    return runner


def prune(keep: int = 12):
    """Delete all but the newest songs."""
    if CACHE.is_dir():
        for old in sorted(CACHE.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True)[keep:]:
            old.unlink(missing_ok=True)
