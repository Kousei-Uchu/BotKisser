"""Plays the shared music queue (utils/arcade/music.py) in a voice channel."""
import asyncio
import json
import logging
import os
import re
import secrets
import shlex
import shutil
import threading
import subprocess
import sys
import time
from dataclasses import replace
from pathlib import Path
from typing import Optional

import discord
from discord import app_commands
from discord.ext import commands, tasks

from utils.arcade import music
from utils.arcade.music import parse_spotify_url
from utils.arcade.store import cmd, listen
from utils.music import levels, stream
from utils.music.match import MatchTarget, SearchCandidate, pick_audio_source, pick_video_source

log = logging.getLogger(__name__)

# The store is billed per command, so look for web-panel requests less often when nothing is playing.
# Slash commands don't wait for this: they start the queue themselves.
IDLE_POLL_SECONDS = 12


def _ytdlp_base() -> list[str]:
    found = shutil.which("yt-dlp")
    # fall back to the module installed beside the bot (sys.executable is the venv's Python)
    return [found] if found else [sys.executable, "-m", "yt_dlp"]


def ytdlp_stream_url(query: str, download: bool = False) -> Optional[dict]:
    """Resolve a URL or ytsearch query to a direct audio stream plus metadata, optionally saving the audio."""
    extra = []
    if download:  # m4a plays in every browser
        stream.CACHE.mkdir(parents=True, exist_ok=True)
        extra = ["--no-simulate", "--match-filter", "!is_live",
                 "-o", str(stream.CACHE / f"{secrets.token_urlsafe(24)}.%(ext)s")]
    cmdline = _ytdlp_base() + ["-f", "bestaudio[ext=m4a]/bestaudio/best" if download else "bestaudio/best", "-J",
                               "--no-playlist", "--quiet", "--no-warnings", *extra, "--", query]
    r = subprocess.run(cmdline, capture_output=True, text=True, timeout=90)
    if r.returncode != 0:
        log.warning("yt-dlp failed for %s: %s", query, r.stderr.strip()[-400:])
        return None
    info = json.loads(r.stdout)
    if info.get("entries") is not None:  # searches come back as a list
        info = next((e for e in info["entries"] if e), None)
    saved = (info or {}).get("requested_downloads") or [{}]
    if not info or not (saved[0].get("filepath") if download else info.get("url")):
        return None
    vid = info.get("id") or ""
    webpage = info.get("webpage_url") or query
    # extract youtube id from common URL forms
    m = re.search(r'(?:v=|youtu\.be/|/shorts/)([A-Za-z0-9_-]{11})', str(webpage))
    youtube_id = m.group(1) if m else (vid if re.fullmatch(r'[A-Za-z0-9_-]{11}', str(vid)) else "")
    return {
        "file": saved[0].get("filepath"),
        "stream_url": info.get("url"),
        "headers": info.get("http_headers") or {},
        "title": info.get("title") or query,
        "artist": info.get("artist") or info.get("uploader") or "",
        "thumb": info.get("thumbnail") or "",
        "duration": int(info.get("duration") or 0),
        "webpage_url": webpage,
        "youtube_id": youtube_id,
        "id": vid,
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
            meta = music.fetch_spotify_oembed(url)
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
        # A confident music video wins. No video, or a doubtful one, falls back to the audio match.
        pick = pick_video_source(raw, replace(target, intent="video"))
        if not pick or not pick.confident:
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


def stopped_early(item: dict, ended_at: float) -> bool:
    """The audio gave out almost at once, which is what a refused stream link looks like."""
    return (item.get("duration") or 0) > 15 and ended_at - item.get("started_at", 0) < 5


def _load_opus():
    if not discord.opus.is_loaded():
        try:
            discord.opus._load_default()
        except Exception as e:
            log.warning("Opus load failed: %s", e)


def _humans(channel) -> int:
    return sum(1 for m in channel.members if not m.bot)


class MusicCog(commands.Cog):
    """Plays music from the queue in a voice channel."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self._lock = asyncio.Lock()
        self._voice_lock = asyncio.Lock()  # the queue and commands both connect
        self._vc: Optional[discord.VoiceClient] = None
        self._next_idle_check = 0.0
        self._showing_now = True  # clear any "now playing" left over from before a restart
        self._stop_count = 0      # bumped by /music_leave so a track still loading is dropped
        self._current: Optional[dict] = None  # the track handed to Discord, until it has been filed away
        self._how = "end"         # why it stopped: "end", "skip" or "back"
        self._ended_at = 0.0
        self._prepared: dict[str, asyncio.Task] = {}  # songs being fetched ahead of time
        self._end_timer = None
        self._closing = threading.Event()
        self._server = None
        self._last_error_log = 0.0
        self._tasks: set[asyncio.Task] = set()
        self.player_loop.start()

    async def cog_load(self):
        loop = asyncio.get_running_loop()
        wake = lambda: loop.call_soon_threadsafe(self._kick)
        threading.Thread(target=listen, args=(music.WAKE, wake, self._closing), daemon=True).start()
        if stream.enabled():
            self._server = await stream.serve()

    async def cog_unload(self):
        self.player_loop.cancel()
        self._closing.set()
        if self._end_timer:
            self._end_timer.cancel()
        if self._server:
            await self._server.cleanup()

    async def _resolve(self, item: dict) -> Optional[dict]:
        url = str(item.get("source_url") or "")
        if url.startswith("http") and not music.allowed_url(url):
            return None
        try:
            query = await asyncio.to_thread(resolve_to_youtube_source, item)
            # download only for legacy Pi-served audio cache mode; iframe mode needs youtube_id only
            download = bool(stream.enabled() and stream.base_url() and os.getenv("MUSIC_ACTIVITY_MODE", "iframe") != "iframe")
            return await asyncio.to_thread(ytdlp_stream_url, query, download)
        except Exception as e:
            log.warning("could not resolve %s: %r", url, e)
            return None

    async def _prefetch(self):
        """Start fetching the next song now, so it is ready when this one ends."""
        head = (await asyncio.to_thread(music.get_queue))[:1]
        for item in head:
            sp = parse_spotify_url(str(item.get("source_url") or ""))
            if item["id"] not in self._prepared and not (sp and sp["type"] != "track"):
                self._prepared = {item["id"]: asyncio.create_task(self._resolve(item))}

    async def _activity_tick(self) -> bool:
        """The bot is the clock for listeners' devices. True while the current song is still going."""
        skip, paused, raw = await asyncio.to_thread(cmd, "MGET", music.KEY_SKIP, music.KEY_PAUSE, music.KEY_NOW)
        now = json.loads(raw) if raw else None
        if now and now.get("id") == self._current["id"]:
            self._current = now
        if self._end_timer:
            self._end_timer.cancel()
        if skip:
            await asyncio.to_thread(cmd, "DEL", music.KEY_SKIP)
            self._how = "back" if skip == "back" else "skip"
        else:
            left = (self._current.get("duration") or 600) - music.elapsed(self._current)
            if paused == "1" or left > 0:
                if paused != "1":
                    self._end_timer = asyncio.get_running_loop().call_later(left + 0.05, self._kick)
                await self._prefetch()
                return True
            self._how = "end"
        self._ended_at = time.time()
        self._next_idle_check = 0.0
        return False

    def _playing(self) -> bool:
        return bool(self._vc and self._vc.is_connected() and (self._vc.is_playing() or self._vc.is_paused()))

    def _kick(self):
        """Start the queue now instead of waiting for the next poll."""
        self._next_idle_check = 0.0
        task = asyncio.create_task(self._run_tick())
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _run_tick(self):
        async with self._lock:
            try:
                await self._tick()
            except Exception as e:
                if time.time() - self._last_error_log > 60:
                    log.warning("music tick failed: %r", e)
                    self._last_error_log = time.time()

    @tasks.loop(seconds=4)
    async def player_loop(self):
        if not self._lock.locked():
            await self._run_tick()

    @player_loop.before_loop
    async def before_player_loop(self):
        await self.bot.wait_until_ready()

    async def _tick(self):
        # Activity playback (legacy audio tunnel or iframe/YouTube sync) is timer-driven, not VC-driven.
        if self._current and (self._current.get("audio") or self._current.get("youtube_id")) and await self._activity_tick():
            return
        if self._playing():
            skip, paused = await asyncio.to_thread(cmd, "MGET", music.KEY_SKIP, music.KEY_PAUSE)
            if skip:
                await asyncio.to_thread(cmd, "DEL", music.KEY_SKIP)
                self._how = "back" if skip == "back" else "skip"
                self._vc.stop()
                self._next_idle_check = 0.0
                return
            elif paused == "1" and self._vc.is_playing():
                self._vc.pause()
            elif paused != "1" and self._vc.is_paused():
                self._vc.resume()
            await self._prefetch()
            return

        if self._current:
            await self._file_away(self._current)
            self._current = None

        if time.monotonic() < self._next_idle_check:
            return
        self._next_idle_check = time.monotonic() + IDLE_POLL_SECONDS
        if not await asyncio.to_thread(music.queue_length):
            if self._showing_now:
                await asyncio.to_thread(music.set_now, None)
                await asyncio.to_thread(music.set_paused, False)
                self._showing_now = False
            return

        vc = None
        if not stream.enabled():
            vc = await self._voice_for_queue()
            if not vc or vc.is_playing() or vc.is_paused():
                return

        item = await asyncio.to_thread(music.pop_next)
        if item:
            await self._play(vc, item)

    async def _voice_for_queue(self) -> Optional[discord.VoiceClient]:
        # Work out where to play before taking anything off the queue, so a failure loses nothing
        stops = self._stop_count
        st = await asyncio.to_thread(music.get_state)
        guild = self.bot.get_guild(int(st["guild_id"])) if st.get("guild_id") else None
        channel = guild.get_channel(int(st["voice_channel_id"])) if guild and st.get("voice_channel_id") else None
        if not isinstance(channel, (discord.VoiceChannel, discord.StageChannel)):
            return None
        vc = await self._ensure_voice(guild, channel)
        if not vc:
            await asyncio.to_thread(music.set_error, "Couldn't join the voice channel. The queue is kept.")
            return None
        if stops != self._stop_count:  # /music_leave ran while we were connecting
            await vc.disconnect(force=True)
            self._vc = None
            return None
        return vc

    async def _file_away(self, item: dict):
        if self._how != "end" or not stopped_early(item, self._ended_at):
            await asyncio.to_thread(music.finish, {k: v for k, v in item.items() if k != "retried"}, self._how)
        elif not item.get("retried"):  # one more go with a fresh link
            again = {k: v for k, v in item.items() if k not in ("started_at", "paused_at", "webpage_url", "audio", "audio_base")}
            await asyncio.to_thread(music.push_front, [dict(again, retried=True)])
        else:  # leave it out, or repeat would try it forever
            await asyncio.to_thread(music.set_error, f"Couldn't play “{item.get('title')}”, so it was skipped.")

    async def _play(self, vc: discord.VoiceClient, item: dict):
        stops = self._stop_count
        await asyncio.to_thread(cmd, "DEL", music.KEY_SKIP)

        # An album or playlist queued before its tracks could be listed: expand it in place
        sp = parse_spotify_url(str(item.get("source_url") or ""))
        if sp and sp["type"] != "track":
            found = await asyncio.to_thread(music.resolve_spotify_tracks, sp["url"])
            who = {k: item.get(k, "") for k in ("requested_by", "requested_by_name")}
            items = [music.normalize_item(**{**t, **who}) for t in found[:music.QUEUE_LIMIT]]
            if not items:
                await asyncio.to_thread(music.set_error, f"Couldn't read the Spotify {sp['type']}.")
                return
            await asyncio.to_thread(music.push_front, items[1:])
            for n, track in enumerate(items):  # keep the album's place in the unshuffled order
                track["order"] = item.get("order", 0) + n
            item = items[0]

        url = str(item.get("source_url") or "")
        ready = self._prepared.pop(item.get("id"), None)
        resolved = await ready if ready else await self._resolve(item)
        if not resolved:
            await asyncio.to_thread(music.set_error, f"Couldn't play “{item.get('title') or url}”, so it was skipped.")
            self._next_idle_check = 0.0
            return

        # Finding the audio takes a while: respect a leave or skip made in the meantime
        skipped = await asyncio.to_thread(cmd, "GET", music.KEY_SKIP)
        if stops != self._stop_count or (vc and not vc.is_connected()):
            return
        if skipped:
            await asyncio.to_thread(cmd, "DEL", music.KEY_SKIP)
            await asyncio.to_thread(music.finish, item, "back" if skipped == "back" else "skip")
            self._next_idle_check = 0.0
            return

        now = dict(item)
        now.update({k: resolved.get(k) or item.get(k) for k in ("title", "artist", "thumb", "duration")})
        now["webpage_url"] = resolved["webpage_url"]
        now["started_at"] = time.time()

        if not vc:
            await self._play_in_activity(now, resolved)
            return

        _load_opus()
        source = discord.FFmpegPCMAudio(
            resolved["stream_url"],
            before_options="-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5 -nostdin "
                           + shlex.join(levels.header_args(resolved["headers"])),
            options="-vn",
        )

        def _after(err):
            self._ended_at = time.time()
            if err:
                log.warning("player error: %s", err)
            self._next_idle_check = 0.0  # start the next track on the next poll

        self._how = "end"
        vc.play(source, after=_after)
        self._current = now
        self._showing_now = True
        log.info("playing: %s", now.get("title"))
        if await asyncio.to_thread(cmd, "GET", music.KEY_PAUSE) == "1":
            vc.pause()
            now["paused_at"] = now["started_at"]
        await asyncio.to_thread(music.set_now, now)
        await asyncio.to_thread(music.add_history, now)
        if 0 < (now.get("duration") or 0) <= levels.MAX_SECONDS:
            self._measuring = asyncio.create_task(self._measure(now["id"], resolved["stream_url"], resolved["headers"]))

    async def _play_in_activity(self, now: dict, resolved: dict):
        mode = os.getenv("MUSIC_ACTIVITY_MODE", "iframe")
        if mode == "iframe":
            now.update(
                youtube_id=resolved.get("youtube_id") or "",
                webpage_url=resolved.get("webpage_url") or now.get("webpage_url") or "",
                started_at=time.time() + 1.0,  # small lead for clients to load iframe
            )
        else:
            path = resolved.get("file") or ""
            now.update(audio=Path(path).name, audio_base=stream.base_url(), started_at=time.time() + stream.LEAD)
        if await asyncio.to_thread(cmd, "GET", music.KEY_PAUSE) == "1":
            now["paused_at"] = now["started_at"]
        await asyncio.to_thread(music.set_now, now)
        self._current = now
        self._showing_now = True
        log.info("playing: %s", now.get("title"))
        await asyncio.to_thread(music.add_history, now)
        if mode != "iframe":
            await asyncio.to_thread(stream.prune)
            if 0 < (now.get("duration") or 0) <= levels.MAX_SECONDS and resolved.get("file"):
                self._measuring = asyncio.create_task(self._measure(now["id"], resolved["file"], {}))
        else:
            if 0 < (now.get("duration") or 0) <= levels.MAX_SECONDS and resolved.get("stream_url"):
                self._measuring = asyncio.create_task(self._measure(now["id"], resolved["stream_url"], resolved.get("headers") or {}))
        self._kick()  # sets the end-of-song timer and fetches the next one

    async def _measure(self, item_id: str, url: str, headers: dict):
        try:
            await asyncio.to_thread(levels.publish, item_id, url, headers)
        except Exception as e:  # only the panel's light show depends on this
            log.warning("could not measure the track: %s", type(e).__name__)

    async def _ensure_voice(self, guild: discord.Guild, channel) -> Optional[discord.VoiceClient]:
        async with self._voice_lock:
            return await self._connect_voice(guild, channel)

    async def _connect_voice(self, guild: discord.Guild, channel) -> Optional[discord.VoiceClient]:
        _load_opus()
        vc = guild.voice_client
        try:
            if vc and vc.is_connected():
                if vc.channel.id != channel.id:
                    await vc.move_to(channel)
            else:
                if vc:  # a dead connection blocks a new one
                    await vc.disconnect(force=True)
                vc = await channel.connect(timeout=15, reconnect=True)
        except Exception as e:
            log.warning("Voice connect failed: %r", e)
            return None
        self._vc = vc
        return vc

    async def _claim_channel(self, interaction: discord.Interaction) -> Optional[str]:
        """Point playback at the caller's voice channel. Returns why it couldn't, or None."""
        if stream.enabled():
            return None  # listeners play it themselves, in the Activity
        voice = getattr(interaction.user, "voice", None)
        vc = interaction.guild.voice_client
        connected = bool(vc and vc.is_connected())
        if not voice or not voice.channel:
            return None if connected else "Join a voice channel and it will start."
        target = voice.channel
        if connected and vc.channel.id != target.id and _humans(vc.channel):
            return f"I'm already playing for people in {vc.channel.mention}."
        if not await self._ensure_voice(interaction.guild, target):
            return "I couldn't join your voice channel. Check my Connect and Speak permissions."
        await asyncio.to_thread(music.set_state, voice_channel_id=str(target.id), guild_id=str(interaction.guild.id))
        return None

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

    async def _answer(self, interaction: discord.Interaction):
        if not await self._open_panel(interaction):
            await interaction.response.defer(ephemeral=True)

    @staticmethod
    async def _say(interaction: discord.Interaction, text: str):
        await interaction.followup.send(text[:1900], ephemeral=True, allowed_mentions=discord.AllowedMentions.none())

    async def _control_refusal(self, interaction: discord.Interaction) -> Optional[str]:
        """Only people listening, or moderators, can control what others are hearing."""
        vc = interaction.guild.voice_client
        if not vc or not vc.is_connected() or interaction.user.guild_permissions.move_members:
            return None
        voice = interaction.user.voice
        if voice and voice.channel and voice.channel.id == vc.channel.id:
            return None
        return f"Join {vc.channel.mention} to control the music."

    @app_commands.command(name="music_join", description="Bring the music player into your voice channel")
    @app_commands.guild_only()
    async def music_join(self, interaction: discord.Interaction):
        if not interaction.user.voice or not interaction.user.voice.channel:
            return await interaction.response.send_message("Join a voice channel first.", ephemeral=True)
        await self._answer(interaction)
        problem = await self._claim_channel(interaction)
        if problem:
            return await self._say(interaction, problem)
        self._kick()
        await self._say(interaction, f"Joined {interaction.user.voice.channel.mention}.")

    @app_commands.command(name="music_leave", description="Stop the music and leave the voice channel")
    @app_commands.guild_only()
    async def music_leave(self, interaction: discord.Interaction):
        refusal = await self._control_refusal(interaction)
        if refusal:
            return await interaction.response.send_message(refusal, ephemeral=True)
        await interaction.response.defer(ephemeral=True)
        self._stop_count += 1
        self._current = None
        # forget the channel first, or the player would rejoin on its next poll
        await asyncio.to_thread(music.set_state, voice_channel_id=None)
        vc = interaction.guild.voice_client
        if vc:
            await vc.disconnect(force=True)
        self._vc = None
        await asyncio.to_thread(music.set_now, None)
        await asyncio.to_thread(music.set_paused, stream.enabled())  # paused, or the Activity would carry on
        await self._say(interaction, "Stopped. The queue is kept.")

    @app_commands.command(name="music_play", description="Add a song or playlist to the music queue")
    @app_commands.describe(query="Song name, or a YouTube, Spotify, SoundCloud or Bandcamp link")
    @app_commands.guild_only()
    async def music_play(self, interaction: discord.Interaction, query: str):
        await self._answer(interaction)
        try:
            items = await asyncio.to_thread(
                music.resolve_add, query, str(interaction.user.id), interaction.user.display_name)
        except ValueError as e:
            return await self._say(interaction, str(e))
        except Exception as e:
            log.warning("music_play could not queue: %r", e)
            return await self._say(interaction, "I couldn't reach the queue just now. Try again in a moment.")
        problem = await self._claim_channel(interaction)
        if not await self._control_refusal(interaction):  # only listeners can unpause
            await asyncio.to_thread(music.set_paused, False)
        self._kick()
        what = f"**{discord.utils.escape_markdown(items[0]['title'])}**" if len(items) == 1 else f"**{len(items)} tracks**"
        await self._say(interaction, f"Added {what} to the queue." + (f"\n{problem}" if problem else ""))

    async def _control(self, interaction: discord.Interaction, action: str):
        refusal = await self._control_refusal(interaction)
        if refusal:
            return await interaction.response.send_message(refusal, ephemeral=True)
        await interaction.response.defer(ephemeral=True)
        if stream.enabled():
            if action == "skip":
                await asyncio.to_thread(music.request_skip)
            else:
                await asyncio.to_thread(music.set_paused, action == "pause")
            self._kick()
            return await self._say(interaction, {"skip": "Skipped.", "pause": "Paused.", "resume": "Resumed."}[action])
        vc = interaction.guild.voice_client
        if not vc or not (vc.is_playing() or vc.is_paused()):
            return await self._say(interaction, "Nothing is playing.")
        if action == "skip":
            await asyncio.to_thread(music.set_paused, False)
            self._how = "skip"
            vc.stop()
            self._kick()
            return await self._say(interaction, "Skipped.")
        await asyncio.to_thread(music.set_paused, action == "pause")
        vc.pause() if action == "pause" else vc.resume()
        await self._say(interaction, "Paused." if action == "pause" else "Resumed.")

    @app_commands.command(name="music_skip", description="Skip the current track")
    @app_commands.guild_only()
    async def music_skip(self, interaction: discord.Interaction):
        await self._control(interaction, "skip")

    @app_commands.command(name="music_pause", description="Pause the music")
    @app_commands.guild_only()
    async def music_pause(self, interaction: discord.Interaction):
        await self._control(interaction, "pause")

    @app_commands.command(name="music_resume", description="Resume paused music")
    @app_commands.guild_only()
    async def music_resume(self, interaction: discord.Interaction):
        await self._control(interaction, "resume")

    @app_commands.command(name="music_queue", description="Show what's playing and what's next")
    @app_commands.guild_only()
    async def music_queue(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        state = await asyncio.to_thread(music.public_state)
        name = lambda it: discord.utils.escape_markdown(str(it.get("title") or it.get("source_url")))[:90]
        embed = discord.Embed(title="Music queue", color=discord.Color.blurple())
        if state["now"]:
            embed.add_field(name="Paused" if state["state"]["paused"] else "Now playing", value=name(state["now"]), inline=False)
        queue = state["queue"]
        lines = [f"{n}. {name(it)}" for n, it in enumerate(queue[:10], 1)]
        if len(queue) > 10:
            lines.append(f"…and {len(queue) - 10} more")
        embed.add_field(name="Up next", value="\n".join(lines) or "Nothing queued. Add something with /music_play.", inline=False)
        await interaction.followup.send(embed=embed, ephemeral=True)

    @app_commands.command(name="music_panel", description="Open the music player")
    @app_commands.guild_only()
    async def music_panel(self, interaction: discord.Interaction):
        await self._answer(interaction)
        token = secrets.token_urlsafe(24)
        await asyncio.to_thread(cmd, "SET", f"music:token:{token}", str(interaction.user.id), "EX", 60 * 60 * 24 * 7)
        try:
            with open("data/arcade_host.txt") as f:
                host = f.read().strip()
        except OSError:
            host = os.environ.get("ARCADE_HOST", "")
        if host:
            await self._say(interaction, f"Use it outside Discord for 7 days (keep this link to yourself):\nhttps://{host}/music#token={token}")


async def setup(bot: commands.Bot):
    await bot.add_cog(MusicCog(bot))
