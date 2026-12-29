import asyncio
import json
import logging
import os
import re
import shutil
import time
import urllib.parse
import urllib.request
from typing import Optional

import discord
from discord import app_commands
from discord.ext import commands, tasks

from utils.arcade.store import cmd
from utils.music.match import MatchTarget, SearchCandidate, pick_audio_source

log = logging.getLogger(__name__)

SPOTIFY_RE = re.compile(r"https?://open\.spotify\.com/(track|album|playlist|artist)/([A-Za-z0-9]+)")
YOUTUBE_RE = re.compile(r"(https?://)?(www\.)?(youtube\.com|youtu\.be|music\.youtube\.com)/")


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


def _queue_pop():
    raw = cmd("LPOP", "music:queue")
    if not raw:
        return None
    try:
        return json.loads(raw)
    except Exception:
        return None


def _queue_push(item: dict) -> None:
    cmd("RPUSH", "music:queue", json.dumps(item))


def _state() -> dict:
    st = _jget("music:state", {}) or {}
    st.setdefault("paused", False)
    st.setdefault("volume", 100)
    st.setdefault("voice_channel_id", None)
    st.setdefault("guild_id", None)
    return st


def _set_state(**patch) -> dict:
    st = _state()
    st.update(patch)
    st["updated_at"] = int(time.time())
    _jset("music:state", st)
    return st


def _set_now(item: Optional[dict]) -> None:
    if item is None:
        cmd("DEL", "music:now")
    else:
        _jset("music:now", item)


def _now() -> Optional[dict]:
    return _jget("music:now")


def _add_history(item: dict) -> None:
    item = dict(item)
    item["played_at"] = int(time.time())
    cmd("LPUSH", "music:history", json.dumps(item))
    cmd("LTRIM", "music:history", 0, 49)


def parse_spotify_url(url: str):
    m = SPOTIFY_RE.search(url or "")
    if not m:
        return None
    return {"type": m.group(1), "id": m.group(2), "url": m.group(0)}


def resolve_spotify_tracks(url: str):
    try:
        from utils.music.spotify import SpotifyClient
        client = SpotifyClient()
        return client.resolve_url(url)
    except Exception:
        return []


def fetch_spotify_oembed(spotify_url: str) -> dict:
    q = urllib.parse.urlencode({"url": spotify_url})
    req = urllib.request.Request(
        f"https://open.spotify.com/oembed?{q}",
        headers={"User-Agent": "Mozilla/5.0"},
    )
    with urllib.request.urlopen(req, timeout=10) as r:
        data = json.loads(r.read().decode("utf-8"))
    return {
        "title": data.get("title") or "",
        "artist": data.get("author_name") or "",
        "thumb": data.get("thumbnail_url") or "",
    }


def _ytdlp_base() -> list[str]:
    ytdlp = shutil.which("yt-dlp")
    if ytdlp:
        return [ytdlp]
    # common venv locations
    for cand in ("./venv/bin/yt-dlp", os.path.expanduser("~/code/The-Den-Bot/venv/bin/yt-dlp")):
        if os.path.exists(cand):
            return [cand]
    return ["python3", "-m", "yt_dlp"]


def ytdlp_json(query: str) -> Optional[dict]:
    """Use yt-dlp to resolve a URL/search to metadata (no download)."""
    cmdline = _ytdlp_base() + [
        "-J",
        "--no-playlist",
        "--skip-download",
        "--quiet",
        "--no-warnings",
        query,
    ]
    import subprocess

    r = subprocess.run(cmdline, capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        return None
    try:
        return json.loads(r.stdout)
    except Exception:
        return None


def ytdlp_stream_url(query: str) -> Optional[dict]:
    """Resolve to a direct audio stream URL + metadata."""
    cmdline = _ytdlp_base() + [
        "-f",
        "bestaudio/best",
        "-g",
        "--print-json",
        "--no-playlist",
        "--quiet",
        "--no-warnings",
        query,
    ]
    import subprocess

    r = subprocess.run(cmdline, capture_output=True, text=True, timeout=90)
    if r.returncode != 0:
        return None
    lines = [l for l in r.stdout.splitlines() if l.strip()]
    if not lines:
        return None
    # last line is usually json, first is URL (with -g --print-json)
    info = {}
    stream = None
    for line in lines:
        if line.startswith("http://") or line.startswith("https://"):
            stream = line.strip()
        else:
            try:
                info = json.loads(line)
            except Exception:
                pass
    if not stream:
        # sometimes only json
        stream = info.get("url")
    if not stream:
        return None
    return {
        "stream_url": stream,
        "title": info.get("title") or query,
        "artist": info.get("artist") or info.get("uploader") or "",
        "thumb": info.get("thumbnail") or "",
        "duration": int(info.get("duration") or 0),
        "webpage_url": info.get("webpage_url") or query,
    }


def _candidate_from_item(item: dict) -> SearchCandidate:
    """Build a SearchCandidate from a queued item (Spotify or plain)."""
    url = str(item.get("source_url") or "")
    title = str(item.get("title") or "")
    artist = str(item.get("artist") or "")
    isrc = str(item.get("isrc") or "") or None
    spotify_id = str(item.get("spotify_id") or "") or None
    duration_s = item.get("duration")
    duration_ms = float(duration_s) * 1000 if isinstance(duration_s, (int, float)) and duration_s > 0 else None
    thumb = str(item.get("thumb") or "") or None
    album = str(item.get("album") or "") or None
    sp = parse_spotify_url(url)
    origin = "spotify" if sp else ("youtube" if ("youtube.com" in url or "youtu.be" in url) else "spotify")
    youtube_id = None
    if "youtube.com/watch" in url or "youtu.be/" in url:
        # extract simple id
        m = re.search(r"[?&]v=([A-Za-z0-9_-]{6,})", url)
        if not m:
            m = re.search(r"youtu\.be/([A-Za-z0-9_-]{6,})", url)
        if m:
            youtube_id = m.group(1)
    # Build artists list like Waveform when we have a single artist name
    artists = []
    if artist:
        # preserve comma-separated display but keep structured list simple
        names = [a.strip() for a in re.split(r",\s*", artist) if a.strip()] or [artist]
        artists = [{"name": n} for n in names]
    return SearchCandidate(
        id=f"spotify:{spotify_id}" if spotify_id else (f"youtube:{youtube_id}" if youtube_id else f"raw:{abs(hash(url))}"),
        origin=origin,
        title=title or url,
        author=artist,
        raw_title=title or url,
        url=url,
        youtube_id=youtube_id,
        spotify_id=spotify_id,
        isrc=isrc,
        duration_ms=duration_ms,
        thumbnail_url=thumb,
        album_name=album,
        artists=artists,
        album_meta={"name": album} if album else {},
    )


def resolve_to_youtube_source(item: dict) -> str:
    """Waveform-style match: pick the best YouTube source for this item.

    Returns a YouTube URL (preferred) or a ytsearch fallback query.
    """
    url = str(item.get("source_url") or "")
    # Direct YouTube URL: use as-is
    if url.startswith("http://") or url.startswith("https://"):
        sp = parse_spotify_url(url)
        if not sp and ("youtube.com" in url or "youtu.be" in url or "music.youtube.com" in url):
            return url
        # Spotify URL (or other) - fall through to matching
        if not sp:
            # generic URL (soundcloud etc) - let yt-dlp handle
            if not url.startswith("ytsearch"):
                return url

    # ytsearch passthrough
    if url.startswith("ytsearch"):
        return url

    raw = _candidate_from_item(item)
    target = MatchTarget(
        title=raw.title or str(item.get("title") or ""),
        author=raw.author or str(item.get("artist") or ""),
        duration_ms=raw.duration_ms,
        intent="audio",
    )

    # If we have no title/artist but it's a Spotify track, try oembed
    if not target.title and parse_spotify_url(url):
        try:
            meta = fetch_spotify_oembed(url)
            target.title = str(meta.get("title") or "")
            target.author = str(meta.get("artist") or "")
            raw.title = target.title
            raw.author = target.author
        except Exception:
            pass

    # If still nothing useful, fall back
    if not target.title and not target.author:
        q = url
        return f"ytsearch1:{q} audio"

    try:
        pick = pick_audio_source(raw, target)
        cand = pick.candidate
        if cand.url and ("youtube.com" in cand.url or "youtu.be" in cand.url):
            log.info("match pick (%s, confident=%s): %s -> %s", pick.strategy, pick.confident, target.author + " - " + target.title, cand.url)
            return cand.url
        if cand.youtube_id:
            return f"https://www.youtube.com/watch?v={cand.youtube_id}"
    except Exception as e:
        log.warning("Waveform match failed, falling back to ytsearch: %s", e)

    # Fallback: old behavior
    q = f"{target.author} - {target.title}".strip(" -") or url
    return f"ytsearch1:{q} audio"


def resolve_to_query(item: dict) -> str:
    """Back-compat wrapper: resolve item to a YouTube URL/search query."""
    return resolve_to_youtube_source(item)


class MusicCog(commands.Cog):
    """Plays music from the web queue in a voice channel."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self._voice: Optional[discord.VoiceClient] = None
        self._skip_requested = False
        self._lock = asyncio.Lock()
        self._last_store_error = 0.0
        self.player_loop.start()

    def cog_unload(self):
        self.player_loop.cancel()

    async def _open_panel(self, interaction: discord.Interaction) -> bool:
        """Answer the command by opening the Activity on the music panel.

        Must be the first response. Returns False, leaving the interaction unanswered, if Discord refuses."""
        arcade = self.bot.get_cog("Arcade")
        if arcade:
            try:
                # Discord allows 3 seconds to answer, so don't wait long on the store
                await asyncio.wait_for(asyncio.to_thread(
                    arcade.pending.__setitem__, str(interaction.user.id), ("music", "daily")), 1.5)
            except Exception as e:
                log.warning("could not preselect the music panel, opening the lobby: %r", e)
        try:
            await interaction.response.launch_activity()
            return True
        except discord.HTTPException as e:
            log.warning("could not launch the Activity: %s", e)
            return False

    async def _ensure_voice(self, guild: discord.Guild, channel: discord.VoiceChannel) -> Optional[discord.VoiceClient]:
        if not discord.opus.is_loaded():
            try:
                discord.opus._load_default()
            except Exception:
                pass
        vc = guild.voice_client
        if vc and vc.is_connected():
            if vc.channel.id != channel.id:
                await vc.move_to(channel)
            self._voice = vc
            return vc
        try:
            vc = await channel.connect(timeout=15, reconnect=True)
        except Exception as e:
            log.warning("Voice connect failed: %s", e)
            return None
        self._voice = vc
        return vc

    async def _play_item_direct(self, guild: discord.Guild, vc: discord.VoiceClient, item: dict):
        async with self._lock:
            if vc.is_playing() or vc.is_paused():
                return
            query = await asyncio.to_thread(resolve_to_query, item)
            resolved = await asyncio.to_thread(ytdlp_stream_url, query)
            if not resolved:
                log.warning("direct play: could not resolve %s", query)
                return
            if not discord.opus.is_loaded():
                try:
                    discord.opus._load_default()
                except Exception:
                    pass
            now = dict(item)
            now.update({
                "title": resolved.get("title") or item.get("title"),
                "artist": resolved.get("artist") or item.get("artist"),
                "thumb": resolved.get("thumb") or item.get("thumb"),
                "duration": resolved.get("duration") or item.get("duration"),
                "webpage_url": resolved.get("webpage_url"),
                "started_at": int(time.time()),
            })
            try:
                await asyncio.to_thread(_set_now, now)
                await asyncio.to_thread(_add_history, now)
            except Exception:
                pass
            source = discord.FFmpegPCMAudio(
                resolved["stream_url"],
                before_options="-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5 -nostdin",
                options="-vn",
            )
            def _after(err):
                if err:
                    log.warning("player error: %s", err)
            vc.play(source, after=_after)
            log.info("direct play started: %s", now.get("title"))

    @tasks.loop(seconds=5)
    async def player_loop(self):
        if self._lock.locked():
            return
        async with self._lock:
            try:
                await self._tick()
            except Exception as e:
                now = time.time()
                if now - self._last_store_error > 60:
                    log.warning("music tick failed: %s", e)
                    self._last_store_error = now
                await asyncio.sleep(5)

    async def _tick(self):
        st = await asyncio.to_thread(_state)
        # handle skip
        skip = await asyncio.to_thread(cmd, "GET", "music:skip")
        if skip and self._voice and (self._voice.is_playing() or self._voice.is_paused()):
            await asyncio.to_thread(cmd, "DEL", "music:skip")
            self._voice.stop()
            return

        pause_flag = await asyncio.to_thread(cmd, "GET", "music:pause")
        if self._voice:
            if pause_flag == "1" and self._voice.is_playing():
                self._voice.pause()
            elif pause_flag != "1" and self._voice.is_paused():
                self._voice.resume()

        if self._voice and (self._voice.is_playing() or self._voice.is_paused()):
            return

        # nothing playing; get next item
        item = await asyncio.to_thread(_queue_pop)
        if not item:
            if await asyncio.to_thread(_now):
                await asyncio.to_thread(_set_now, None)
            return

        # Expand unexpanded spotify album/playlist items
        sp = parse_spotify_url(str(item.get("source_url") or ""))
        if sp and item.get("kind") in {"album", "playlist", "artist"}:
            tracks = await asyncio.to_thread(resolve_spotify_tracks, sp["url"])
            if tracks:
                # push rest back in front (reverse so first plays next)
                rest = [tr.to_item() for tr in tracks[1:200]]
                # prepend rest in order: easiest rebuild
                existing = await asyncio.to_thread(cmd, "LRANGE", "music:queue", 0, 499) or []
                await asyncio.to_thread(cmd, "DEL", "music:queue")
                for t in rest:
                    t["id"] = f"{int(time.time()*1000)}-{abs(hash(t['source_url']+t.get('title','')))%100000}"
                    t["requested_by"] = item.get("requested_by")
                    t["added_at"] = int(time.time())
                    await asyncio.to_thread(cmd, "RPUSH", "music:queue", json.dumps(t))
                for e in existing:
                    await asyncio.to_thread(cmd, "RPUSH", "music:queue", e)
                first = tracks[0].to_item()
                first["requested_by"] = item.get("requested_by")
                item = first
            # if expansion failed, fall through and try to resolve as a search

        guild_id = st.get("guild_id") or os.environ.get("DISCORD_GUILD_ID") or os.environ.get("ARCADE_SERVER_ID")
        channel_id = st.get("voice_channel_id")
        if not guild_id or not channel_id:
            # no target VC configured; put it back at front
            await asyncio.to_thread(cmd, "LPUSH", "music:queue", json.dumps(item))
            await asyncio.to_thread(_set_now, None)
            return

        guild = self.bot.get_guild(int(guild_id))
        if not guild:
            return
        channel = guild.get_channel(int(channel_id))
        if not isinstance(channel, (discord.VoiceChannel, discord.StageChannel)):
            return
        vc = await self._ensure_voice(guild, channel)
        if not vc:
            return

        query = await asyncio.to_thread(resolve_to_query, item)
        resolved = await asyncio.to_thread(ytdlp_stream_url, query)
        if not resolved:
            item["error"] = "Could not resolve audio"
            _set_now(item)
            return

        now = dict(item)
        now.update({
            "title": resolved.get("title") or item.get("title"),
            "artist": resolved.get("artist") or item.get("artist"),
            "thumb": resolved.get("thumb") or item.get("thumb"),
            "duration": resolved.get("duration") or item.get("duration"),
            "webpage_url": resolved.get("webpage_url"),
            "started_at": int(time.time()),
        })
        await asyncio.to_thread(_set_now, now)
        await asyncio.to_thread(_add_history, now)

        if not discord.opus.is_loaded():
            try:
                discord.opus._load_default()
                log.info("Opus loaded before play")
            except Exception as e:
                log.warning("Opus load failed before play: %s", e)
        source = discord.FFmpegPCMAudio(
            resolved["stream_url"],
            before_options="-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5 -nostdin",
            options="-vn",
        )

        def _after(err):
            if err:
                log.warning("player error: %s", err)

        if vc.is_connected():
            vc.play(source, after=_after)

    @player_loop.before_loop
    async def before_player_loop(self):
        await self.bot.wait_until_ready()

    @app_commands.command(name="music_join", description="Join your voice channel for music playback")
    async def music_join(self, interaction: discord.Interaction):
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            await interaction.response.send_message("Use this in a server.", ephemeral=True)
            return
        if not interaction.user.voice or not interaction.user.voice.channel:
            await interaction.response.send_message("Join a voice channel first.", ephemeral=True)
            return
        ch = interaction.user.voice.channel
        if not await self._open_panel(interaction):
            await interaction.response.defer(ephemeral=True)
        vc = await self._ensure_voice(interaction.guild, ch)
        if not vc:
            await interaction.followup.send("Couldn't join voice channel.", ephemeral=True)
            return
        await asyncio.to_thread(_set_state, voice_channel_id=str(ch.id), guild_id=str(interaction.guild.id))
        await interaction.followup.send(f"Joined {ch.mention}.", ephemeral=True)

    @app_commands.command(name="music_leave", description="Leave the voice channel")
    async def music_leave(self, interaction: discord.Interaction):
        if not interaction.guild:
            await interaction.response.send_message("Use this in a server.", ephemeral=True)
            return
        vc = interaction.guild.voice_client
        if vc:
            await vc.disconnect(force=True)
        await asyncio.to_thread(_set_now, None)
        await interaction.response.send_message("Left voice channel.", ephemeral=True)

    @app_commands.command(name="music_play", description="Add a Spotify/YouTube URL or search to the music queue")
    @app_commands.describe(query="Spotify URL, YouTube URL, or search text")
    async def music_play(self, interaction: discord.Interaction, query: str):
        if not await self._open_panel(interaction):
            await interaction.response.defer(ephemeral=True)
        sp = parse_spotify_url(query)
        if sp:
            tracks = await asyncio.to_thread(resolve_spotify_tracks, sp["url"])
            if tracks:
                for tr in tracks[:200]:
                    item = tr.to_item()
                    item["id"] = f"{int(time.time()*1000)}-{abs(hash(item['source_url']+item.get('title','')))%100000}"
                    item["requested_by"] = str(interaction.user.id)
                    item["added_at"] = int(time.time())
                    _queue_push(item)
                await asyncio.to_thread(cmd, "SET", "music:wake", str(int(time.time())))
                if len(tracks) == 1:
                    t = tracks[0]
                    await interaction.followup.send(f"Queued: **{t.title}** — {t.artist}", ephemeral=True)
                else:
                    await interaction.followup.send(f"Queued **{len(tracks)}** tracks from Spotify {sp['type']}.", ephemeral=True)
                return
            # fallback
            try:
                meta = await asyncio.to_thread(fetch_spotify_oembed, sp["url"])
            except Exception:
                meta = {}
            source_url = sp["url"]
            title = meta.get("title") or query
            artist = meta.get("artist") or ""
            thumb = meta.get("thumb") or ""
            kind = sp["type"]
        elif query.startswith("http://") or query.startswith("https://"):
            source_url = query
            title = query
            artist = ""
            thumb = ""
            kind = "url"
        else:
            source_url = "ytsearch1:" + query
            title = query
            artist = ""
            thumb = ""
            kind = "search"
        item = {
            "id": f"{int(time.time()*1000)}-{abs(hash(source_url))%100000}",
            "source_url": source_url,
            "title": title,
            "artist": artist,
            "thumb": thumb,
            "kind": kind,
            "requested_by": str(interaction.user.id),
            "added_at": int(time.time()),
        }
        # try direct start when idle (most reliable, avoids redis flakiness)
        direct_started = False
        try:
            if interaction.guild:
                vc = interaction.guild.voice_client
                # join invoker's VC if needed
                if (not vc or not vc.is_connected()) and isinstance(interaction.user, discord.Member) and interaction.user.voice and interaction.user.voice.channel:
                    ch = interaction.user.voice.channel
                    vc = await self._ensure_voice(interaction.guild, ch)
                    try:
                        await asyncio.to_thread(_set_state, guild_id=interaction.guild.id, voice_channel_id=ch.id)
                    except Exception:
                        pass
                elif vc and isinstance(interaction.user, discord.Member) and interaction.user.voice and interaction.user.voice.channel:
                    # if user is in a different VC, move there
                    target = interaction.user.voice.channel
                    if vc.channel.id != target.id:
                        vc = await self._ensure_voice(interaction.guild, target)
                        try:
                            await asyncio.to_thread(_set_state, guild_id=interaction.guild.id, voice_channel_id=target.id)
                        except Exception:
                            pass
                if vc and not vc.is_playing() and not vc.is_paused():
                    await interaction.followup.send(f"Playing: **{title}** in <#{vc.channel.id}>", ephemeral=True)
                    await self._play_item_direct(interaction.guild, vc, item)
                    direct_started = True
        except Exception as e:
            log.warning("direct play failed: %s", e)
            direct_started = False
        if not direct_started:
            try:
                _queue_push(item)
            except Exception:
                pass
            try:
                await asyncio.to_thread(cmd, "SET", "music:wake", str(int(time.time())))
            except Exception:
                pass
            if not interaction.response.is_done():
                await interaction.followup.send(f"Queued: **{title}**", ephemeral=True)
            else:
                # already sent "Playing" only on direct path; send queued if not sent
                try:
                    # if we didn't send playing message above, send queued
                    pass
                except Exception:
                    pass

    @app_commands.command(name="music_skip", description="Skip the current track")
    async def music_skip(self, interaction: discord.Interaction):
        await asyncio.to_thread(cmd, "SET", "music:skip", str(int(time.time())))
        if interaction.guild and interaction.guild.voice_client:
            vc = interaction.guild.voice_client
            if vc.is_playing() or vc.is_paused():
                vc.stop()
        await interaction.response.send_message("Skip requested.", ephemeral=True)

    @app_commands.command(name="music_resume", description="Resume paused music")
    async def music_resume(self, interaction: discord.Interaction):
        try:
            await asyncio.to_thread(cmd, "SET", "music:pause", "0")
        except Exception:
            pass
        if interaction.guild and interaction.guild.voice_client:
            vc = interaction.guild.voice_client
            if vc.is_paused():
                vc.resume()
        await interaction.response.send_message("Resumed.", ephemeral=True)

    @app_commands.command(name="music_pause", description="Pause music")
    async def music_pause(self, interaction: discord.Interaction):
        try:
            await asyncio.to_thread(cmd, "SET", "music:pause", "1")
        except Exception:
            pass
        if interaction.guild and interaction.guild.voice_client:
            vc = interaction.guild.voice_client
            if vc.is_playing():
                vc.pause()
        await interaction.response.send_message("Paused.", ephemeral=True)

    @app_commands.command(name="music_queue", description="Show the music queue")
    async def music_queue(self, interaction: discord.Interaction):
        now = await asyncio.to_thread(_now)
        raw = await asyncio.to_thread(cmd, "LRANGE", "music:queue", 0, 19) or []
        lines = []
        if now:
            lines.append(f"**Now:** {now.get('title') or now.get('source_url')}")
        for i, item in enumerate(raw[:10]):
            try:
                it = json.loads(item)
            except Exception:
                continue
            lines.append(f"{i+1}. {it.get('title') or it.get('source_url')}")
        if not lines:
            lines.append("Queue is empty.")
        await interaction.response.send_message("\n".join(lines)[:1900], ephemeral=True)

    @app_commands.command(name="music_panel", description="Open the music panel")
    async def music_panel(self, interaction: discord.Interaction):
        import secrets
        if not await self._open_panel(interaction):
            await interaction.response.defer(ephemeral=True)
        token = secrets.token_urlsafe(18)
        await asyncio.to_thread(cmd, "SET", f"music:token:{token}", str(interaction.user.id), "EX", 60*60*24*7)
        host = ""
        try:
            host = open("data/arcade_host.txt").read().strip()
        except Exception:
            host = os.environ.get("ARCADE_HOST", "")
        if host:
            url = f"https://{host}/music?token={token}"
        else:
            url = f"/music?token={token} (arcade host unknown)"
        await interaction.followup.send(f"Outside Discord (7 days): {url}", ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(MusicCog(bot))
