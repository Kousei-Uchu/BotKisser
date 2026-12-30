"""Bass, mid and treble loudness for a whole track, so the web panel can move with the music.

The panel can't hear the voice channel, so the bot measures each track once and stores the result.
"""
import base64
import subprocess
import threading
from array import array

from utils.arcade import music

FPS, RATE, MAX_SECONDS = 10, 16000, 1200
FILTER = ("aformat=channel_layouts=mono,aresample=16000,aformat=sample_fmts=fltp:channel_layouts=mono,asplit=3[a][b][c];[a]lowpass=f=200[l];"
          "[b]highpass=f=200,lowpass=f=2000[m];[c]highpass=f=2000[h];[l][m][h]amerge=inputs=3,aformat=sample_fmts=s16:sample_rates=16000[o]")
_one_at_a_time = threading.Lock()  # the Pi is also encoding the audio


def analyse(source: str) -> str:
    """base64 of 3 bytes (bass, mid, treble) for every tenth of a second."""
    reconnect = ["-reconnect", "1", "-reconnect_streamed", "1", "-reconnect_delay_max", "5"]
    pcm = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", *(reconnect if source.startswith("http") else []),
         "-t", str(MAX_SECONDS), "-i", source, "-vn", "-filter_complex", "[0:a]" + FILTER,
         "-map", "[o]", "-f", "s16le", "-"],
        capture_output=True, timeout=90, check=True).stdout
    samples = array("h", pcm[: len(pcm) // 6 * 6])
    step = RATE // FPS * 3
    loud = [[sum(map(abs, part)) / len(part)
             for part in (samples[i + band:i + step:3] for i in range(0, len(samples), step)) if part]
            for band in range(3)]
    peaks = [sorted(band)[int(len(band) * 0.95)] if band else 0 for band in loud]
    # a floor, so a band with next to nothing in it isn't blown up to full brightness
    tops = [max(peak, max(peaks) * 0.15, 1) for peak in peaks]
    bands = [[min(255, int(v / top * 255)) for v in band] for band, top in zip(loud, tops)]
    return base64.b64encode(bytes(v for frame in zip(*bands) for v in frame)).decode()


def publish(item_id: str, source: str) -> None:
    with _one_at_a_time:
        if (music._jget(music.KEY_NOW) or {}).get("id") != item_id:
            return  # skipped while waiting
        music.cmd("SET", f"music:levels:{item_id}", analyse(source), "EX", 3600)
