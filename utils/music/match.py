"""
Port of Waveform's searching/matching logic (WaveformBackendKit/Acquire).

Covers TextMatching + Match scoring/ranking and a yt-dlp-backed YouTube search.
This is intentionally close to the Swift source so behavior stays aligned.
"""
from __future__ import annotations

import json
import math
import os
import re
import subprocess
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Optional

from .spotify import SpotifyTrack


# ---------------------------------------------------------------------------
# TextMatching (port of TextMatching.swift)
# ---------------------------------------------------------------------------

_NOISE_PATTERNS = [
    r"official\s*(music\s*)?video",
    r"official\s*audio",
    r"official\s*lyric\s*video",
    r"lyric\s*video",
    r"visualizer",
    r"audio\s*only",
    r"hq\s*audio",
    r"topic",
    r"remaster(ed)?(\s*\d{2,4})?",
    r"\bhd\b",
    r"\b4k\b",
    r"\blyrics?\b",
    r"\(explicit\)",
    r"\[explicit\]",
]
_BRACKETED_NOISE_RE = re.compile(
    r"\s*[\[(][^)\]]*(official|audio|video|lyric|visualizer|hd|4k|topic)[^)\]]*[\])]\s*",
    re.I,
)
_TRAILING_DASH_RE = re.compile(r"\s*[-–—]\s*$")
_WS_RE = re.compile(r"\s+")
_DASH_SPLIT_RE = re.compile(r"\s[-–—]\s")


def normalize_text(value: str) -> str:
    import unicodedata
    folded = unicodedata.normalize("NFKD", (value or "").lower())
    folded = "".join(ch for ch in folded if not unicodedata.combining(ch))
    folded = folded.replace("'", "").replace("\u2019", "")
    collapsed = re.sub(r"[^\w]+", " ", folded, flags=re.UNICODE)
    return collapsed.strip()


def strip_title_noise(title: str) -> str:
    t = title or ""
    t = _BRACKETED_NOISE_RE.sub(" ", t)
    for pattern in _NOISE_PATTERNS:
        t = re.sub(pattern, " ", t, flags=re.I)
    t = _TRAILING_DASH_RE.sub("", t)
    collapsed = _WS_RE.sub(" ", t).strip()
    return collapsed if collapsed else (title or "").strip()


def clean_artist_name(artist: Optional[str], channel: Optional[str], title: Optional[str]) -> str:
    name = (artist if artist else channel) or ""
    name = name.strip()
    name = re.sub(r"\s*-\s*topic$", "", name, flags=re.I)
    name = re.sub(r"\s*vevo$", "", name, flags=re.I)
    name = name.strip()
    looks_empty = (
        not name
        or re.search(r"^topic$", name, flags=re.I) is not None
        or re.search(r"provided to youtube", title or "", flags=re.I) is not None
    )
    if looks_empty:
        parts = _DASH_SPLIT_RE.split(title or "")
        from_title = parts[0] if parts else ""
        name = strip_title_noise(from_title)
    return name if name else "Unknown Artist"


def parse_artist_title(raw_title: str, channel: Optional[str]) -> tuple[str, str]:
    title = (raw_title or "").strip()
    parts = _DASH_SPLIT_RE.split(title)
    if len(parts) >= 2 and re.search(r"topic", parts[0], flags=re.I) is None:
        author = clean_artist_name(parts[0], channel, title)
        rest_title = strip_title_noise(" - ".join(parts[1:]))
        return author, rest_title
    author = clean_artist_name(channel, channel, title)
    return author, strip_title_noise(title)


def dice_coefficient(a: str, b: str) -> float:
    s1 = list(normalize_text(a))
    s2 = list(normalize_text(b))
    if not s1 or not s2:
        return 0.0
    if s1 == s2:
        return 1.0
    if len(s1) < 2 or len(s2) < 2:
        return 1.0 if s1 == s2 else 0.0
    bigrams: dict[str, int] = {}
    for i in range(len(s1) - 1):
        gram = "".join(s1[i:i + 2])
        bigrams[gram] = bigrams.get(gram, 0) + 1
    overlap = 0
    for i in range(len(s2) - 1):
        gram = "".join(s2[i:i + 2])
        count = bigrams.get(gram, 0)
        if count > 0:
            bigrams[gram] = count - 1
            overlap += 1
    return (2 * overlap) / ((len(s1) - 1) + (len(s2) - 1))


def duration_score(expected_sec: Optional[float], actual_sec: Optional[float], window: float = 120) -> float:
    if not expected_sec or not actual_sec or expected_sec <= 0 or actual_sec <= 0:
        return 0.35
    delta = abs(expected_sec - actual_sec)
    if delta <= 2:
        return 1.0
    if delta >= window:
        return 0.0
    return 1.0 - (delta / window)


def parse_clock_duration(text: Optional[str]) -> Optional[float]:
    if not text or not text.strip():
        return None
    s = text.strip()
    try:
        return float(s)
    except Exception:
        pass
    parts = s.split(":")
    try:
        values = [float(p) for p in parts]
    except Exception:
        return None
    if len(values) == 3:
        return values[0] * 3600 + values[1] * 60 + values[2]
    if len(values) == 2:
        return values[0] * 60 + values[1]
    return None

# ---------------------------------------------------------------------------
# Match (port of Match.swift)
# ---------------------------------------------------------------------------

WEIGHTS = {
    "title": 0.27,
    "artist": 0.18,
    "duration": 0.09,
    "keywords": 0.20,
    "channel": 0.20,
    "views": 0.22,
    "waveform": 0.15,
}

MIN_VIDEO_MATCH_SCORE = 0.55
MIN_VIDEO_KEYWORD_SCORE = 0.35

VIDEO_BONUS_PATTERNS = [
    r"official\s*(music\s*)?video", r"music\s*video", r"\bomv\b", r"\bmv\b",
]
VIDEO_PENALTY_PATTERNS = [
    r"lyric", r"audio\s*only", r"sped\s*up", r"nightcore", r"slowed", r"8d\s*audio",
    r"cover", r"karaoke", r"live\s*(at|from|on)", r"performance", r"reaction",
    r"hour\s*version", r"official\s*audio", r"provided to youtube", r"topic",
    r"visualizer", r"fan\s*(made|video|edit|art)", r"unofficial", r"tribute",
    r"type\s*beat", r"instrumental", r"\bremix\b", r"\bmashup\b", r"\bedit\b", r"\btiktok\b",
]
AUDIO_BONUS_PATTERNS = [
    r"official\s*audio", r"provided to youtube", r"topic", r"visualizer",
]
# videoPenaltyPatterns minus the four that are good for audio and minus lyric/audio only
AUDIO_PENALTY_PATTERNS = [
    r"sped\s*up", r"nightcore", r"slowed", r"8d\s*audio",
    r"cover", r"karaoke", r"live\s*(at|from|on)", r"performance", r"reaction",
    r"hour\s*version", r"fan\s*(made|video|edit|art)", r"unofficial", r"tribute",
    r"type\s*beat", r"instrumental", r"\bremix\b", r"\bmashup\b", r"\bedit\b", r"\btiktok\b",
]


@dataclass
class MatchTarget:
    title: str
    author: str
    duration_ms: Optional[float]
    intent: str  # "audio" | "video"


@dataclass
class SearchCandidate:
    id: str
    origin: str  # "youtube" | "spotify"
    title: str
    author: str
    raw_title: str
    url: str
    channel: Optional[str] = None
    youtube_id: Optional[str] = None
    spotify_id: Optional[str] = None
    isrc: Optional[str] = None
    duration_ms: Optional[float] = None
    view_count: Optional[float] = None
    thumbnail_url: Optional[str] = None
    album_name: Optional[str] = None
    artists: list[dict[str, Any]] = field(default_factory=list)
    album_meta: dict[str, Any] = field(default_factory=dict)


@dataclass
class MatchScoreParts:
    title: float = 0.0
    artist: float = 0.0
    duration: float = 0.0
    keywords: float = 0.0
    channel: float = 0.0
    waveform: Optional[float] = None
    views: float = 0.0


@dataclass
class ScoredCandidate:
    candidate: SearchCandidate
    total: float
    parts: MatchScoreParts


@dataclass
class SourcePick:
    candidate: SearchCandidate
    forced: bool
    ranked: list[ScoredCandidate]
    strategy: str
    confident: bool
    query: Optional[str] = None


def _artist_in(text: str, artist: str) -> float:
    a = normalize_text(artist)
    t = normalize_text(text)
    if not a or not t:
        return 0.0
    if a in t:
        return 1.0
    return dice_coefficient(a, t)


def _keyword_score(text: str, bonus: list[str], penalty: list[str]) -> float:
    value = 0.45
    if any(re.search(p, text, flags=re.I) for p in bonus):
        value += 0.45
    if any(re.search(p, text, flags=re.I) for p in penalty):
        value -= 0.5
    return max(0.0, min(1.0, value))


def _relative_view_scores(candidates: list[SearchCandidate]) -> list[float]:
    values: list[Optional[float]] = []
    for c in candidates:
        v = c.view_count
        if v is None or v <= 0:
            values.append(None)
        else:
            values.append(math.log10(v))
    valid = [v for v in values if v is not None]
    if not valid:
        return [0.25 for _ in candidates]
    lo, hi = min(valid), max(valid)
    if hi == lo:
        return [1.0 for _ in candidates]
    out = []
    for v in values:
        if v is None:
            out.append(0.25)
        else:
            out.append(0.25 + ((v - lo) / (hi - lo)) * 0.75)
    return out


def score_candidate(target: MatchTarget, candidate: SearchCandidate,
                    waveform: Optional[float] = None, relative_views: float = 0.25) -> ScoredCandidate:
    target_title = strip_title_noise(target.title)
    cand_title = strip_title_noise(candidate.title if candidate.title else candidate.raw_title)
    title = dice_coefficient(target_title, cand_title)

    artist_haystack = " ".join([x for x in [candidate.author, candidate.channel, candidate.raw_title, candidate.title] if x])
    artist = max(_artist_in(artist_haystack, target.author), dice_coefficient(target.author, candidate.author))

    expected_sec = (target.duration_ms / 1000) if target.duration_ms else None
    actual_sec = (candidate.duration_ms / 1000) if candidate.duration_ms else None
    duration = duration_score(expected_sec, actual_sec)

    haystack = f"{candidate.raw_title} {candidate.title} {candidate.channel or ''}"
    want_video = target.intent == "video"
    keywords = _keyword_score(
        haystack,
        VIDEO_BONUS_PATTERNS if want_video else AUDIO_BONUS_PATTERNS,
        VIDEO_PENALTY_PATTERNS if want_video else AUDIO_PENALTY_PATTERNS,
    )

    channel_name = candidate.channel or ""
    if re.search(r"topic", channel_name, flags=re.I):
        channel = 0.2 if want_video else 0.9
    elif re.search(r"vevo", channel_name, flags=re.I):
        channel = 0.95 if want_video else 0.6
    else:
        channel = 0.5

    wave = waveform if waveform is not None else 0.5
    use_wave = 0.0 if waveform is None else WEIGHTS["waveform"]
    rest_scale = 1.0 - use_wave

    base = (
        WEIGHTS["title"] * title
        + WEIGHTS["artist"] * artist
        + WEIGHTS["duration"] * duration
        + WEIGHTS["keywords"] * keywords
        + WEIGHTS["views"] * relative_views
        + WEIGHTS["channel"] * channel
    )
    total = base * rest_scale + use_wave * wave

    parts = MatchScoreParts(
        title=title, artist=artist, duration=duration, keywords=keywords,
        channel=channel, waveform=waveform, views=relative_views,
    )
    return ScoredCandidate(candidate=candidate, total=total, parts=parts)


def rank_candidates(target: MatchTarget, candidates: list[SearchCandidate],
                    waveforms: Optional[dict[str, float]] = None) -> list[ScoredCandidate]:
    waveforms = waveforms or {}
    view_scores = _relative_view_scores(candidates)
    scored = [
        score_candidate(target, c, waveform=waveforms.get(c.id), relative_views=view_scores[i])
        for i, c in enumerate(candidates)
    ]
    scored.sort(key=lambda s: s.total, reverse=True)
    return scored


def qualifies(scored: ScoredCandidate) -> bool:
    return scored.total >= MIN_VIDEO_MATCH_SCORE and (scored.parts.keywords or 0) >= MIN_VIDEO_KEYWORD_SCORE

# ---------------------------------------------------------------------------
# YouTube search backend (yt-dlp) + pick logic (port of Match.swift)
# ---------------------------------------------------------------------------

def _yt_dlp_bin() -> str:
    here = os.path.dirname(os.path.abspath(__file__))
    venv = os.path.abspath(os.path.join(here, "..", "..", "venv", "bin", "yt-dlp"))
    if os.path.isfile(venv) and os.access(venv, os.X_OK):
        return venv
    return os.environ.get("YTDLP_BIN", "yt-dlp")


def youtube_search(query: str, limit: int = 5) -> list[SearchCandidate]:
    """Search YouTube via yt-dlp (web search). Mirrors YouTubeSearch.search."""
    q = (query or "").strip()
    if not q:
        return []
    cmd = [
        _yt_dlp_bin(),
        f"ytsearch{max(1, limit)}:{q}",
        "--dump-single-json",
        "--flat-playlist",
        "--no-warnings",
        "--skip-download",
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=25)
    except Exception:
        return []
    if proc.returncode != 0 or not proc.stdout.strip():
        return []
    try:
        data = json.loads(proc.stdout)
    except Exception:
        return []
    entries = data.get("entries") or []
    out: list[SearchCandidate] = []
    for e in entries:
        if not isinstance(e, dict):
            continue
        vid = e.get("id") or e.get("url")
        if not vid:
            continue
        title = e.get("title") or ""
        channel = e.get("channel") or e.get("uploader") or e.get("uploader_id") or ""
        url = e.get("webpage_url") or e.get("url") or f"https://www.youtube.com/watch?v={vid}"
        if isinstance(url, str) and url and not url.startswith("http"):
            # flat-playlist may give bare id
            url = f"https://www.youtube.com/watch?v={url}"
            if not vid or len(str(vid)) < 5:
                vid = e.get("id") or vid
        # parse artist/title from raw title like Waveform would
        author, clean_title = parse_artist_title(title, channel)
        duration = e.get("duration")
        duration_ms = float(duration) * 1000 if isinstance(duration, (int, float)) and duration > 0 else None
        view_count = e.get("view_count")
        vc = float(view_count) if isinstance(view_count, (int, float)) and view_count > 0 else None
        thumb = None
        thumbs = e.get("thumbnails")
        if isinstance(thumbs, list) and thumbs:
            # pick last (usually largest)
            for t in reversed(thumbs):
                if isinstance(t, dict) and t.get("url"):
                    thumb = t["url"]
                    break
        if not thumb:
            thumb = e.get("thumbnail")
        out.append(SearchCandidate(
            id=f"youtube:{vid}",
            origin="youtube",
            title=clean_title or title,
            author=author,
            raw_title=title,
            channel=channel or None,
            url=url,
            youtube_id=str(vid),
            duration_ms=duration_ms,
            view_count=vc,
            thumbnail_url=thumb,
        ))
    # dedupe by id preserving order
    seen: set[str] = set()
    deduped = []
    for c in out:
        if c.id in seen:
            continue
        seen.add(c.id)
        deduped.append(c)
    return deduped


def _merged_candidate(raw: SearchCandidate, winner: SearchCandidate) -> SearchCandidate:
    """Port of Match.mergedCandidate."""
    return SearchCandidate(
        id=winner.id,
        origin=winner.origin,
        title=raw.title,
        author=raw.author,
        raw_title=raw.raw_title,
        channel=winner.channel or raw.raw_title,
        url=winner.url,
        youtube_id=winner.youtube_id or raw.youtube_id,
        spotify_id=winner.spotify_id or raw.spotify_id,
        isrc=raw.isrc or winner.isrc,
        duration_ms=winner.duration_ms,
        view_count=winner.view_count,
        thumbnail_url=winner.thumbnail_url,
        album_name=raw.album_name or winner.album_name,
        artists=raw.artists if raw.artists else winner.artists,
        album_meta=raw.album_meta if raw.album_meta else winner.album_meta,
    )


def _isrc_qualifies(scored: ScoredCandidate) -> bool:
    # looser floor: ISRC pool is already scoped to one recording
    return (scored.parts.duration or 0) >= 0.75


def isrc_search(isrc: str, raw: SearchCandidate, target: MatchTarget) -> Optional[SourcePick]:
    """Port of Match.isrcSearch."""
    candidates = youtube_search(isrc, limit=5)
    if not candidates:
        return None
    ranked = rank_candidates(target, candidates)
    if not ranked or not _isrc_qualifies(ranked[0]):
        return None
    winner = ranked[0]
    winner_candidate = _merged_candidate(raw, winner.candidate)
    return SourcePick(candidate=winner_candidate, forced=False, ranked=ranked,
                      strategy="isrc_search", confident=True, query=isrc)


def weighted_search(raw: SearchCandidate, target: MatchTarget) -> SourcePick:
    """Port of Match.weightedSearch."""
    query = f"{target.author} {target.title}".strip()
    try:
        candidates = youtube_search(query, limit=8)
    except Exception:
        candidates = []
    if raw.origin == "youtube":
        candidates.insert(0, raw)
    # dedupe
    seen: set[str] = set()
    deduped = []
    for c in candidates:
        if c.id in seen:
            continue
        seen.add(c.id)
        deduped.append(c)
    ranked = rank_candidates(target, deduped)
    if not ranked:
        return SourcePick(candidate=raw, forced=False, ranked=[], strategy="fallback_url", confident=False, query=query)
    winner = ranked[0]
    winner_candidate = _merged_candidate(raw, winner.candidate)
    confident = qualifies(winner)
    return SourcePick(candidate=winner_candidate, forced=False, ranked=ranked,
                      strategy="weighted_search", confident=confident, query=query)


def pick_audio_source(raw: SearchCandidate, target: MatchTarget) -> SourcePick:
    """Port of Match.pickAudioSource (without Genius; audio-only bot use case)."""
    if raw.origin == "youtube":
        return SourcePick(candidate=raw, forced=True, ranked=[], strategy="provided_youtube_id", confident=True)
    if raw.isrc:
        pick = isrc_search(raw.isrc, raw, target)
        if pick:
            return pick
    return weighted_search(raw, target)


# ---- Genius-assisted video matching (Waveform: GeniusClient and Match.pickVideoSource) ----

_BACKEND = os.environ.get("WAVEFORM_BACKEND_URL", "https://waveform-search-backend.vercel.app").rstrip("/")


def _get_json(endpoint: str, **params: Any) -> Any:
    request = urllib.request.Request(f"{endpoint}?{urllib.parse.urlencode(params)}", headers={"User-Agent": "Botkisser"})
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.load(response)


def _video_details(video_id: str) -> tuple[Optional[str], Optional[str]]:
    """(title, channel) from YouTube's oEmbed, or (None, None) if the lookup fails."""
    try:
        data = _get_json("https://www.youtube.com/oembed", url=f"https://www.youtube.com/watch?v={video_id}", format="json")
        return data.get("title"), data.get("author_name")
    except Exception:
        return None, None


def find_official_video(query: str) -> Optional[tuple[list[tuple[str, Optional[str], Optional[str]]], bool]]:
    """Returns (non-Topic videos, no_mv), or None when Genius can't help."""
    hits = _get_json(f"{_BACKEND}/api/genius/search", q=query)["response"]["hits"]
    if not hits:
        return None
    song = _get_json(f"{_BACKEND}/api/genius/song", id=hits[0]["result"]["id"])["response"]["song"]
    results = []
    for media in song.get("media") or []:
        found = media.get("provider") == "youtube" and re.search(r"(?:v=|youtu\.be/)([\w-]{11})", media.get("url") or "")
        if found:
            results.append((found[1], *_video_details(found[1])))
    if not results:
        return None
    filtered = [r for r in results if not re.search(r"-\s*Topic$", r[2] or "", flags=re.I)]
    return filtered, not filtered


def pick_video_source(raw: SearchCandidate, target: MatchTarget, genius: bool = True) -> Optional[SourcePick]:
    """The music video for a track. None means Genius shows there isn't one."""
    query = f"{target.author} {target.title}".strip()
    suffix = ""
    if genius:
        try:
            lookup = find_official_video(query)
        except Exception:
            lookup = None
        if lookup is None:
            suffix = "+genius_no_match"
        else:
            videos, no_mv = lookup
            if no_mv:
                return None
            video_id, title, channel = videos[0]
            found = SearchCandidate(
                id=f"youtube:{video_id}", origin="youtube", title=title or target.title, author=target.author,
                raw_title=title or target.title, channel=channel, youtube_id=video_id,
                url=f"https://www.youtube.com/watch?v={video_id}",
            )
            return SourcePick(candidate=_merged_candidate(raw, found), forced=True, ranked=[],
                              strategy="genius", confident=True, query=query)
    pick = weighted_search(raw, target)
    pick.strategy += suffix
    return pick
