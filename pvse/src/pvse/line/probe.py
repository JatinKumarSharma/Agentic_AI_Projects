"""Video probing shared by the verticals: ffprobe when installed, built-in MP4 reader otherwise."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any, Iterator


def _boxes(data: bytes, start: int = 0, end: int | None = None) -> Iterator[tuple[bytes, int, int]]:
    end = len(data) if end is None else min(end, len(data))
    pos = start
    while pos + 8 <= end:
        size = int.from_bytes(data[pos : pos + 4], "big")
        kind = data[pos + 4 : pos + 8]
        header = 8
        if size == 1:
            if pos + 16 > end:
                return
            size = int.from_bytes(data[pos + 8 : pos + 16], "big")
            header = 16
        elif size == 0:
            size = end - pos
        if size < header or pos + size > end:
            return
        yield kind, pos + header, pos + size
        pos += size


def _find(data: bytes, kind: bytes, start: int, end: int) -> tuple[int, int] | None:
    for box_kind, body_start, body_end in _boxes(data, start, end):
        if box_kind == kind:
            return body_start, body_end
    return None


def _parse_moov(data: bytes) -> dict[str, Any] | None:
    duration: float | None = None
    width: int | None = None
    height: int | None = None
    mvhd = _find(data, b"mvhd", 0, len(data))
    if mvhd is not None:
        body = data[mvhd[0] : mvhd[1]]
        if len(body) >= 20:
            if body[0] == 1 and len(body) >= 32:
                timescale = int.from_bytes(body[20:24], "big")
                raw = int.from_bytes(body[24:32], "big")
            else:
                timescale = int.from_bytes(body[12:16], "big")
                raw = int.from_bytes(body[16:20], "big")
            if timescale > 0 and raw > 0:
                duration = raw / timescale
    for kind, start, end in _boxes(data, 0, len(data)):
        if kind != b"trak":
            continue
        tkhd = _find(data, b"tkhd", start, end)
        mdia = _find(data, b"mdia", start, end)
        hdlr = _find(data, b"hdlr", mdia[0], mdia[1]) if mdia else None
        if tkhd is None or hdlr is None:
            continue
        handler = data[hdlr[0] : hdlr[1]][8:12]
        if handler != b"vide":
            continue
        body = data[tkhd[0] : tkhd[1]]
        if len(body) >= 8:
            w = int.from_bytes(body[-8:-4], "big") / 65536
            h = int.from_bytes(body[-4:], "big") / 65536
            if w > 0 and h > 0:
                width, height = int(round(w)), int(round(h))
                break
    if duration is None and width is None:
        return None
    return {"duration_seconds": duration, "width": width, "height": height}


def probe_mp4(path: Path) -> dict[str, Any] | None:
    """Read duration and frame size from an MP4/MOV file without external tools."""
    try:
        file_size = path.stat().st_size
        with path.open("rb") as fh:
            pos = 0
            while pos + 8 <= file_size:
                fh.seek(pos)
                head = fh.read(8)
                if len(head) < 8:
                    return None
                size = int.from_bytes(head[:4], "big")
                kind = head[4:8]
                header = 8
                if size == 1:
                    ext = fh.read(8)
                    if len(ext) < 8:
                        return None
                    size = int.from_bytes(ext, "big")
                    header = 16
                elif size == 0:
                    size = file_size - pos
                if size < header or pos + size > file_size:
                    return None
                if kind == b"moov":
                    fh.seek(pos + header)
                    return _parse_moov(fh.read(size - header))
                pos += size
    except OSError:
        return None
    return None


def _ffprobe(exe: str, path: Path) -> dict[str, Any] | None:
    try:
        result = subprocess.run(
            [
                exe,
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=width,height,duration:format=duration",
                "-of",
                "json",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=30,
            check=True,
        )
        data = json.loads(result.stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    stream = (data.get("streams") or [{}])[0]
    raw_duration = data.get("format", {}).get("duration") or stream.get("duration")
    try:
        duration = float(raw_duration) if raw_duration is not None else None
    except (TypeError, ValueError):
        duration = None
    width = stream.get("width")
    height = stream.get("height")
    if duration is None and width is None:
        return None
    return {
        "duration_seconds": duration,
        "width": int(width) if isinstance(width, int) else None,
        "height": int(height) if isinstance(height, int) else None,
    }


def probe_video(path: Path) -> tuple[dict[str, Any] | None, str]:
    """Return (info, source); source is "ffprobe", "mp4" or "unavailable"."""
    if not path.exists():
        return None, "unavailable"
    exe = shutil.which("ffprobe")
    if exe is not None:
        info = _ffprobe(exe, path)
        if info is not None:
            return info, "ffprobe"
    info = probe_mp4(path)
    if info is not None:
        return info, "mp4"
    return None, "unavailable"
