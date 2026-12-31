"""A small spectrogram of each track, so the web panel can move with the music.

The panel can't hear the voice channel, so the bot measures each track once and stores the result.
"""
import base64
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from utils.arcade import music

FPS, RATE, SIZE, BINS, MAX_SECONDS = 10, 16000, 1024, 32, 1200
_one_at_a_time = threading.Lock()  # the Pi is also encoding the audio


def header_args(headers) -> list:
    """ffmpeg options that send the same headers yt-dlp did, or YouTube may refuse the link."""
    lines = "".join(f"{k}: {v}\r\n" for k, v in (headers or {}).items() if "\r" not in f"{k}{v}" and "\n" not in f"{k}{v}")
    return ["-headers", lines] if lines else []


def download(url: str, folder: str) -> str:
    """Save the audio with yt-dlp. YouTube often refuses or crawls when ffmpeg reads its stream links directly."""
    found = shutil.which("yt-dlp")
    subprocess.run(
        [*([found] if found else [sys.executable, "-m", "yt_dlp"]), "-f", "bestaudio[abr<=80]/bestaudio/best",
         "--no-playlist", "--quiet", "--no-warnings", "-o", str(Path(folder) / "track.%(ext)s"), "--", url],
        capture_output=True, timeout=180, check=True)
    saved = next(Path(folder).glob("track.*"), None)
    if not saved:
        raise FileNotFoundError("yt-dlp saved no audio")
    return str(saved)


def analyse(source: str, headers=None) -> str:
    """base64 of BINS loudness bytes for the left channel then the right, low to high pitch, for every tenth of a second."""
    import numpy as np  # here, so a missing install only costs the light show

    reconnect = ["-reconnect", "1", "-reconnect_streamed", "1", "-reconnect_delay_max", "5"]
    pcm = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", *(reconnect + header_args(headers) if source.startswith("http") else []),
         "-t", str(MAX_SECONDS), "-i", source, "-vn", "-ac", "2", "-ar", str(RATE), "-f", "s16le", "-"],
        capture_output=True, timeout=90, check=True).stdout
    samples = np.frombuffer(pcm[: len(pcm) // 4 * 4], dtype="<i2").astype(np.float32).reshape(-1, 2)
    if not samples.size:
        return ""
    hop = RATE // FPS
    frames = -(-len(samples) // hop)
    samples = np.pad(samples, ((0, SIZE), (0, 0)))
    window = np.hanning(SIZE).astype(np.float32)
    # pitch is heard in ratios, so the bins are spaced logarithmically from 50 Hz up
    edges = np.geomspace(50, RATE / 2, BINS + 1) * SIZE / RATE
    spans = [(int(lo), max(int(hi), int(lo) + 1)) for lo, hi in zip(edges, edges[1:])]
    rows = np.empty((frames, 2, BINS), dtype=np.float32)
    for n in range(frames):
        power = np.abs(np.fft.rfft(samples[n * hop:n * hop + SIZE] * window[:, None], axis=0)) ** 2
        rows[n] = [[power[lo:hi, c].mean() for lo, hi in spans] for c in (0, 1)]
    # decibels, lifted 3 dB an octave so the quieter high end still shows
    db = 10 * np.log10(rows + 1) + 3 * np.log2(np.geomspace(1, RATE / 100, BINS))
    top = np.percentile(db, 99.5)
    return base64.b64encode((np.clip((db - top + 45) / 45, 0, 1) * 255).astype(np.uint8).tobytes()).decode()


def publish(item_id: str, source: str) -> None:
    """source is the track's page address, or an audio file already on disk."""
    with _one_at_a_time:
        if (music._jget(music.KEY_NOW) or {}).get("id") != item_id:
            return  # skipped while waiting
        with tempfile.TemporaryDirectory() as folder:
            data = analyse(download(source, folder) if source.startswith("http") else source)
        if not data:
            raise ValueError("no audio to measure")
        music.cmd("SET", f"music:levels2:{item_id}", data, "EX", 3600)
