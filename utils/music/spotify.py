"""Spotify metadata via anonymous Web Player tokens (ported from Waveform logic)."""
from __future__ import annotations

import logging
import base64
import hashlib
import hmac
import json
import re
import time
import uuid
import urllib.parse
import urllib.request
from dataclasses import dataclass, asdict
from typing import Any, Optional


USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/140.0.0.0 Safari/537.36"
)
SPOTIFY_HOME = "https://open.spotify.com"
SECRET_CONFIG_URL = (
    "https://raw.githubusercontent.com/CycloneAddons/spotify-token-generator/"
    "main/secrets/secretsBytes.json"
)


def _http_json(url: str, *, method: str = "GET", headers: dict[str, str] | None = None,
               body: bytes | None = None, timeout: int = 20) -> Any:
    req = urllib.request.Request(url, data=body, method=method)
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def _http_text(url: str, *, headers: dict[str, str] | None = None, timeout: int = 20) -> str:
    req = urllib.request.Request(url, method="GET")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="replace")


def _b32_encode(data: bytes) -> str:
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"
    result = []
    bits = 0
    value = 0
    for byte in data:
        value = (value << 8) | byte
        bits += 8
        while bits >= 5:
            result.append(alphabet[(value >> (bits - 5)) & 0x1F])
            bits -= 5
    if bits > 0:
        result.append(alphabet[(value << (5 - bits)) & 0x1F])
    return "".join(result)


def _totp(secret_ints: list[int]) -> str:
    transformed = [byte ^ ((i % 33) + 9) for i, byte in enumerate(secret_ints)]
    digit_string = "".join(str(x) for x in transformed)
    hex_string = "".join(f"{b:02x}" for b in digit_string.encode("utf-8"))
    secret_data = bytes.fromhex(hex_string)
    base32_secret = _b32_encode(secret_data)

    counter = int(time.time()) // 30
    counter_bytes = counter.to_bytes(8, "big")
    key = base64.b32decode(base32_secret + "=" * ((8 - len(base32_secret) % 8) % 8), casefold=True)
    digest = hmac.new(key, counter_bytes, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code = ((digest[offset] & 0x7F) << 24) | (digest[offset + 1] << 16) | \
           (digest[offset + 2] << 8) | digest[offset + 3]
    return f"{code % 1_000_000:06d}"


@dataclass
class SpotifyTrack:
    id: str
    title: str
    artist: str
    url: str
    isrc: str = ""
    duration_ms: int = 0
    thumb: str = ""
    album: str = ""

    def to_item(self) -> dict[str, Any]:
        return {
            "source_url": self.url,
            "title": self.title,
            "artist": self.artist,
            "thumb": self.thumb,
            "duration": int(self.duration_ms / 1000) if self.duration_ms else 0,
            "kind": "track",
            "spotify_id": self.id,
            "isrc": self.isrc,
            "album": self.album,
        }


class SpotifyAuth:
    def __init__(self) -> None:
        self._token: str | None = None
        self._client_id: str | None = None
        self._expires_at: float = 0

    def token(self) -> str:
        if self._token and time.time() < self._expires_at - 30:
            return self._token
        entries = _http_json(SECRET_CONFIG_URL, headers={"User-Agent": USER_AGENT})
        newest = max(entries, key=lambda e: e.get("version", 0))
        version = newest["version"]
        secret = newest["secret"]
        totp = _totp(secret)
        params = urllib.parse.urlencode({
            "reason": "init",
            "productType": "web-player",
            "totp": totp,
            "totpVer": str(version),
            "totpServer": totp,
        })
        data = _http_json(
            f"https://open.spotify.com/api/token?{params}",
            headers={
                "User-Agent": USER_AGENT,
                "Referer": "https://open.spotify.com/",
                "Accept": "application/json",
            },
        )
        self._token = data["accessToken"]
        self._client_id = data.get("clientId")
        exp_ms = int(data.get("accessTokenExpirationTimestampMs") or 0)
        self._expires_at = exp_ms / 1000 if exp_ms else time.time() + 1800
        return self._token

    @property
    def client_id(self) -> str | None:
        self.token()
        return self._client_id


class SpotifyClient:
    def __init__(self) -> None:
        self.auth = SpotifyAuth()
        self.client_version: str | None = None
        self.device_id: str | None = None
        self.client_token: str | None = None
        self.raw_hashes: str | None = None

    # ---------- URL parsing ----------
    @staticmethod
    def parse_url(input_str: str) -> tuple[str, str] | None:
        raw = (input_str or "").strip()
        normalized = raw.replace("spotify:", "https://open.spotify.com/") if raw.startswith("spotify:") else raw
        try:
            u = urllib.parse.urlparse(normalized)
        except Exception:
            return None
        host = (u.hostname or "").lower()
        if "spotify.com" not in host:
            return None
        parts = [p for p in u.path.split("/") if p]
        recognized = {"track", "album", "playlist", "artist"}
        for i, p in enumerate(parts):
            if p in recognized and i + 1 < len(parts):
                return p, parts[i + 1].split("?")[0]
        return None

    # ---------- session ----------
    def ensure_session(self) -> None:
        if self.client_version and self.device_id and self.client_token:
            return
        html = _http_text(SPOTIFY_HOME, headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        })
        m = re.search(r'<script id="appServerConfig" type="text/plain">([^<]+)</script>', html)
        if not m:
            raise RuntimeError("Could not read Spotify Web Player config")
        config = json.loads(base64.b64decode(m.group(1)).decode("utf-8"))
        version = config.get("clientVersion")
        if not version:
            raise RuntimeError("Spotify did not provide client version")
        self.client_version = version
        token = self.auth.token()
        self.device_id = str(uuid.uuid4())
        body = json.dumps({"client_data": {
            "client_version": version,
            "client_id": self.auth.client_id or "",
            "js_sdk_data": {
                "device_brand": "unknown",
                "device_model": "unknown",
                "os": "linux",
                "os_version": "unknown",
                "device_id": self.device_id,
                "device_type": "computer",
            },
        }}).encode("utf-8")
        data = _http_json("https://clienttoken.spotify.com/v1/clienttoken", method="POST", headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        }, body=body)
        granted = data.get("granted_token") or {}
        self.client_token = granted.get("token")
        if not self.client_token:
            raise RuntimeError("Spotify did not return client token")
        _ = token

    # ---------- hashes ----------
    def _load_hashes(self) -> None:
        if self.raw_hashes:
            return
        html = _http_text(SPOTIFY_HOME, headers={"User-Agent": USER_AGENT, "Accept": "text/html,*/*"})
        scripts = re.findall(r'(?i)(?:src=["\']|https?:)?(https?://[^"\' ]+\.js(?:\?[^"\' ]*)?)', html)
        web_player = None
        for s in scripts:
            if "web-player/web-player" in s and s.endswith(".js"):
                web_player = s
                break
        if not web_player:
            raise RuntimeError("Could not locate Spotify Web Player JS bundle")
        js = _http_text(web_player, headers={"User-Agent": USER_AGENT})
        combined = js
        mapping_objects = re.findall(r'\{\d+:"[^"]+"(?:,\d+:"[^"]+")*\}', js)
        if len(mapping_objects) < 5:
            raise RuntimeError("Could not find Spotify chunk mapping tables")
        def parse_map(obj: str) -> dict[int, str]:
            return {int(k): v for k, v in re.findall(r'(\d+):"([^"]*)"', obj)}
        str_map = parse_map(mapping_objects[3])
        hash_map = parse_map(mapping_objects[4])
        for key, hv in hash_map.items():
            sv = str_map.get(key)
            if not sv:
                continue
            url = f"https://open.spotifycdn.com/cdn/build/web-player/{hv}.{sv}.js"
            try:
                combined += "\n" + _http_text(url, headers={"User-Agent": USER_AGENT})
            except Exception:
                pass
        self.raw_hashes = combined

    def _hash_for(self, operation_name: str) -> str | None:
        self._load_hashes()
        raw = self.raw_hashes or ""
        for kind in ("query", "mutation"):
            needle = f'"{operation_name}","{kind}","'
            i = raw.find(needle)
            if i >= 0:
                start = i + len(needle)
                end = raw.find('"', start)
                if end > start:
                    return raw[start:end]
        return None

    # ---------- pathfinder ----------
    def pathfinder(self, operation_name: str, variables: dict[str, Any], method: str = "POST") -> dict[str, Any]:
        access = self.auth.token()
        self.ensure_session()
        if not self.client_token or not self.client_version:
            raise RuntimeError("Spotify session not initialized")
        sha = self._hash_for(operation_name)
        if not sha:
            raise RuntimeError(f"No persisted query hash for {operation_name}")
        extensions = {"persistedQuery": {"version": 1, "sha256Hash": sha}}
        params = urllib.parse.urlencode({
            "operationName": operation_name,
            "variables": json.dumps(variables, separators=(",", ":")),
            "extensions": json.dumps(extensions, separators=(",", ":")),
        })
        url = f"https://api-partner.spotify.com/pathfinder/v1/query?{params}"
        data = _http_json(url, method=method, headers={
            "Content-Type": "application/json;charset=UTF-8",
            "Accept": "application/json",
            "Authorization": f"Bearer {access}",
            "Client-Token": self.client_token,
            "Spotify-App-Version": self.client_version,
            "Accept-Language": "en",
            "Origin": "https://open.spotify.com",
            "Referer": "https://open.spotify.com/",
            "User-Agent": USER_AGENT,
        })
        if "errors" in data:
            raise RuntimeError(f"Spotify pathfinder error for {operation_name}: {data['errors']}")
        return data

    # ---------- mapping ----------
    @staticmethod
    def _spotify_id_from_uri(uri: str | None, kind: str) -> str | None:
        if not uri:
            return None
        prefix = f"spotify:{kind}:"
        return uri[len(prefix):] if uri.startswith(prefix) else None

    @staticmethod
    def _extract_artists(track: dict[str, Any]) -> list[dict[str, Any]]:
        artists = track.get("artists")
        if isinstance(artists, dict) and isinstance(artists.get("items"), list):
            return artists["items"]
        if isinstance(artists, list):
            return artists
        result = []
        if isinstance(track.get("firstArtist"), dict):
            result.append(track["firstArtist"])
        others = track.get("otherArtists")
        if isinstance(others, dict) and isinstance(others.get("items"), list):
            result.extend(others["items"])
        return result

    @staticmethod
    def _extract_image(value: Any) -> str:
        if not isinstance(value, dict):
            return ""
        sources = value.get("sources")
        if isinstance(sources, list) and sources:
            urls = [s.get("url") for s in sources if isinstance(s, dict) and s.get("url")]
            return urls[-1] if urls else ""
        for k in ("large", "medium", "small"):
            v = value.get(k)
            if isinstance(v, str):
                return v
        return ""

    def _map_track(self, track: dict[str, Any]) -> SpotifyTrack | None:
        tid = track.get("id")
        name = track.get("name")
        if not tid or not name:
            return None
        artist_dicts = self._extract_artists(track)
        names = []
        for d in artist_dicts:
            n = ((d.get("profile") or {}).get("name")) or d.get("name")
            if n:
                names.append(n)
        author = ", ".join(names) if names else "Unknown Artist"
        album = track.get("albumOfTrack") if isinstance(track.get("albumOfTrack"), dict) else (track.get("album") if isinstance(track.get("album"), dict) else {})
        cover = self._extract_image(track.get("visualIdentity")) or self._extract_image(album.get("coverArt")) or self._extract_image({"sources": album.get("images") if isinstance(album.get("images"), list) else []})
        dur = ((track.get("duration") or {}).get("totalMilliseconds")) or track.get("duration_ms") or 0
        ext = track.get("externalIds") or track.get("external_ids") or {}
        isrc = ext.get("isrc") or ""
        return SpotifyTrack(
            id=str(tid), title=str(name), artist=author,
            url=f"https://open.spotify.com/track/{tid}",
            isrc=str(isrc), duration_ms=int(dur) if dur else 0,
            thumb=cover, album=str(album.get("name") or ""),
        )

    # ---------- public API ----------
    def get_track(self, track_id: str) -> SpotifyTrack:
        data = self.pathfinder("getTrack", {"uri": f"spotify:track:{track_id}"})
        track = (((data.get("data") or {}).get("trackUnion")) or {})
        mapped = self._map_track(track)
        if not mapped:
            raise RuntimeError(f"Spotify returned invalid track for {track_id}")
        return mapped

    def get_album_tracks(self, album_id: str) -> list[SpotifyTrack]:
        out: list[SpotifyTrack] = []
        offset = 0
        total = 10**9
        while offset < total:
            data = self.pathfinder("getAlbum", {
                "locale": "", "uri": f"spotify:album:{album_id}", "offset": offset, "limit": 343,
            })
            album = (((data.get("data") or {}).get("albumUnion")) or {})
            tracks = (album.get("tracksV2") or {})
            items = tracks.get("items") or []
            for item in items:
                t = item.get("track") or ((item.get("itemV2") or {}).get("data"))
                if isinstance(t, dict):
                    mt = self._map_track(t)
                    if mt:
                        out.append(mt)
            total = int(tracks.get("totalCount") or len(out))
            offset += 343
            if not items:
                break
        return out

    def get_playlist_tracks(self, playlist_id: str) -> list[SpotifyTrack]:
        out: list[SpotifyTrack] = []
        offset = 0
        total = 10**9
        while offset < total:
            data = self.pathfinder("fetchPlaylist", {
                "uri": f"spotify:playlist:{playlist_id}", "offset": offset, "limit": 343,
                "enableWatchFeedEntrypoint": False,
            })
            playlist = (((data.get("data") or {}).get("playlistV2")) or {})
            content = (playlist.get("content") or {})
            items = content.get("items") or []
            for item in items:
                t = ((item.get("itemV2") or {}).get("data")) or item.get("track")
                if isinstance(t, dict):
                    mt = self._map_track(t)
                    if mt:
                        out.append(mt)
            total = int(content.get("totalCount") or len(out))
            offset += 343
            if not items:
                break
        return out

    def get_artist_top_tracks(self, artist_id: str) -> list[SpotifyTrack]:
        data = self.pathfinder("queryArtistOverview", {
            "uri": f"spotify:artist:{artist_id}", "locale": "en",
        }, method="GET")
        artist = (((data.get("data") or {}).get("artistUnion")) or {})
        for key in ("topTracks", "topTracksV2", "popularTracks", "topTracksByRegion"):
            obj = artist.get(key)
            if isinstance(obj, dict) and isinstance(obj.get("items"), list):
                items = obj["items"]
            elif isinstance(obj, list):
                items = obj
            else:
                continue
            out = []
            for item in items:
                t = item.get("track") or ((item.get("itemV2") or {}).get("data")) or item.get("data")
                if isinstance(t, dict):
                    mt = self._map_track(t)
                    if mt:
                        out.append(mt)
            if out:
                return out
        return []

    def resolve_url(self, url: str) -> list[SpotifyTrack]:
        parsed = self.parse_url(url)
        if not parsed:
            raise ValueError("Not a recognized Spotify URL")
        kind, sid = parsed
        if kind == "track":
            return [self.get_track(sid)]
        if kind == "album":
            return self.get_album_tracks(sid)
        if kind == "playlist":
            return self.get_playlist_tracks(sid)
        if kind == "artist":
            return self.get_artist_top_tracks(sid)
        raise ValueError(f"Unsupported Spotify type: {kind}")

    def search_tracks(self, query: str, limit: int = 8) -> list[SpotifyTrack]:
        """Search Spotify tracks without user auth (anonymous web-player token)."""
        q = (query or "").strip()
        if not q:
            return []
        access = self.auth.token()
        params = urllib.parse.urlencode({"q": q, "type": "track", "limit": str(max(1, min(limit, 20)))})
        data = _http_json(f"https://api.spotify.com/v1/search?{params}", headers={
            "Authorization": f"Bearer {access}",
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        })
        items = (((data.get("tracks") or {}).get("items")) or [])
        out: list[SpotifyTrack] = []
        for t in items:
            if isinstance(t, dict):
                mt = self._map_track(t)
                if mt:
                    out.append(mt)
        return out


def search_spotify_tracks(query: str, limit: int = 8) -> list[dict[str, Any]]:
    try:
        return [t.to_item() for t in SpotifyClient().search_tracks(query, limit=limit)]
    except Exception as e:
        logging.getLogger(__name__).warning("Spotify search failed: %r", e)
        return []
