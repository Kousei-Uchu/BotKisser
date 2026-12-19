"""Zstd-compressed JSONL archives for old bot data.

Used to condense bot data older than the retention window into .jsonl.zst files
and to read those archives back when needed.
"""
from __future__ import annotations

import io
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Iterator


def _open_zst_text_writer(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    # Python 3.14+ stdlib
    try:
        from compression import zstd  # type: ignore

        return zstd.open(path, "wt", encoding="utf-8")
    except Exception:
        pass
    # zstandard package
    try:
        import zstandard as zstd  # type: ignore

        fh = path.open("wb")
        cctx = zstd.ZstdCompressor(level=10)
        stream = cctx.stream_writer(fh)
        # TextIOWrapper closes the underlying stream when closed.
        return io.TextIOWrapper(stream, encoding="utf-8", line_buffering=False)
    except Exception as e:
        raise RuntimeError(
            "zstd compression unavailable: install 'zstandard' or use Python with compression.zstd"
        ) from e


def _open_zst_text_reader(path: Path):
    try:
        from compression import zstd  # type: ignore

        return zstd.open(path, "rt", encoding="utf-8")
    except Exception:
        pass
    try:
        import zstandard as zstd  # type: ignore

        fh = path.open("rb")
        dctx = zstd.ZstdDecompressor()
        stream = dctx.stream_reader(fh)
        return io.TextIOWrapper(stream, encoding="utf-8")
    except Exception as e:
        raise RuntimeError(
            "zstd decompression unavailable: install 'zstandard' or use Python with compression.zstd"
        ) from e


def write_jsonl_zst(path: Path, rows: Iterable[dict[str, Any]]) -> int:
    """Write rows as JSONL.zst. Returns row count."""
    tmp = path.with_suffix(path.suffix + ".tmp")
    count = 0
    with _open_zst_text_writer(tmp) as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, separators=(",", ":"), default=str))
            f.write("\n")
            count += 1
    tmp.replace(path)
    return count


def iter_jsonl_zst(path: Path) -> Iterator[dict[str, Any]]:
    """Iterate JSON objects from a .jsonl.zst file."""
    with _open_zst_text_reader(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            yield json.loads(line)


def iter_archives(archive_dir: Path, prefix: str = "") -> Iterator[Path]:
    if not archive_dir.exists():
        return
    files = sorted(archive_dir.glob(f"{prefix}*.jsonl.zst"))
    for p in files:
        if p.is_file():
            yield p


def archive_name(kind: str, when: datetime | None = None) -> str:
    when = when or datetime.now(timezone.utc)
    ts = when.strftime("%Y%m%d-%H%M%S")
    return f"{kind}-{ts}.jsonl.zst"
