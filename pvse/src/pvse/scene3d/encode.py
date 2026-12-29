"""ffmpeg-based MP4 encoding for RGB frame streams."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Iterable


def ffmpeg_exe() -> str:
    configured = os.environ.get("PVSE_FFMPEG")
    if configured and Path(configured).exists():
        return configured
    found = shutil.which("ffmpeg")
    if found:
        return found
    root = Path(__file__).resolve().parents[3]
    for candidate in (
        root / "pvse-studio" / "node_modules" / "ffmpeg-static" / "ffmpeg",
        root / "node_modules" / "ffmpeg-static" / "ffmpeg",
    ):
        if candidate.exists():
            return str(candidate)
    try:
        import imageio_ffmpeg  # type: ignore

        return str(imageio_ffmpeg.get_ffmpeg_exe())
    except Exception:
        return "ffmpeg"


def encode_video(frames: Iterable[bytes], width: int, height: int, fps: int, out_path: Path | str) -> Path:
    """Encode RGB24 frames to an H.264 MP4 at out_path."""
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg_exe(),
        "-y",
        "-loglevel",
        "error",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{width}x{height}",
        "-r",
        str(fps),
        "-i",
        "-",
        "-vf",
        "pad=ceil(iw/2)*2:ceil(ih/2)*2",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(out),
    ]
    process = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert process.stdin is not None
    try:
        for frame in frames:
            try:
                process.stdin.write(frame)
            except OSError:
                # ffmpeg closed its input early; Windows reports this as Errno 22, not BrokenPipeError.
                break
        try:
            process.stdin.close()
        except OSError:
            pass
    except BaseException:
        process.kill()
        process.wait()
        raise
    stderr = process.stderr.read().decode("utf-8", "replace") if process.stderr else ""
    code = process.wait()
    if code != 0:
        detail = stderr.strip()[:400] or "ffmpeg gave no error output"
        raise RuntimeError(f"ffmpeg failed ({code}): {detail}")
    return out
