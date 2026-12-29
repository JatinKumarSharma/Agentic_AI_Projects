"""Runs the Remotion render worker (renderer/dist/render-worker.js) as a subprocess."""

from __future__ import annotations

import asyncio
import inspect
import json
import os
import shutil
from pathlib import Path
from typing import Any, Awaitable, Callable

REPO_ROOT = Path(__file__).resolve().parents[3]
RENDERER_DIR = Path(os.environ.get("PVSE_RENDERER_DIR") or (REPO_ROOT / "renderer"))
WORKER_SCRIPT = RENDERER_DIR / "dist" / "render-worker.js"

ProgressCallback = Callable[[float, str], "Awaitable[None] | None"]


class RenderError(RuntimeError):
    """Raised when the Remotion worker fails or times out."""


MIN_RENDER_TIMEOUT = 900.0
RENDER_SECONDS_PER_VIDEO_SECOND = 3.0
RENDER_TIMEOUT_HEADROOM = 300.0


def default_render_timeout(props: dict[str, Any]) -> float:
    """Render timeout that leaves enough time for the video's own length on a slow CPU."""
    try:
        fps = float(props.get("fps") or 0)
        frames = float(props.get("durationInFrames") or 0)
    except (TypeError, ValueError):
        return MIN_RENDER_TIMEOUT
    if fps <= 0 or frames <= 0:
        return MIN_RENDER_TIMEOUT
    seconds = frames / fps
    return max(MIN_RENDER_TIMEOUT, seconds * RENDER_SECONDS_PER_VIDEO_SECOND + RENDER_TIMEOUT_HEADROOM)


async def render_props(
    props: dict[str, Any],
    workspace: Path,
    output_path: Path,
    on_progress: ProgressCallback | None = None,
    timeout: float | None = None,
    frame_range: tuple[int, int] | None = None,
) -> Path:
    """Render compiled props to an MP4 using the Remotion worker."""
    if timeout is None:
        timeout = default_render_timeout(props)
    if not WORKER_SCRIPT.exists():
        raise RenderError(
            f"Renderer worker not found at {WORKER_SCRIPT}. Run `npm run build` in renderer/ first."
        )
    configured_node = os.environ.get("PVSE_NODE", "").strip()
    node = configured_node if configured_node and Path(configured_node).exists() else shutil.which("node")
    if node is None:
        raise RenderError("Node.js was not found on PATH; it is required to render video.")

    workspace.mkdir(parents=True, exist_ok=True)
    props_path = workspace / "remotion-props.json"
    props_path.write_text(json.dumps(props), encoding="utf-8")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    command = [node, str(WORKER_SCRIPT), str(props_path), str(output_path)]
    if frame_range is not None:
        start, end = int(frame_range[0]), int(frame_range[1])
        command.append(f"{start}-{end}")
    process = await asyncio.create_subprocess_exec(
        *command,
        cwd=str(RENDERER_DIR),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    assert process.stderr is not None
    stderr_task = asyncio.create_task(process.stderr.read())
    error_message: str | None = None

    async def _notify(fraction: float, stage: str) -> None:
        if on_progress is None:
            return
        result = on_progress(fraction, stage)
        if inspect.isawaitable(result):
            await result

    try:
        assert process.stdout is not None
        while True:
            raw_line = await process.stdout.readline()
            if not raw_line:
                break
            line = raw_line.decode("utf-8", errors="replace").strip()
            if not line.startswith("{"):
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            event_type = event.get("type")
            if event_type == "progress":
                await _notify(float(event.get("progress", 0.0)), "rendering")
            elif event_type == "stage":
                await _notify(0.0, str(event.get("stage", "")))
            elif event_type == "error":
                error_message = str(event.get("message", "Unknown render error"))

        await asyncio.wait_for(process.wait(), timeout=timeout)
        stderr_text = (await stderr_task).decode("utf-8", errors="replace").strip()
    except asyncio.TimeoutError as exc:
        process.kill()
        await process.wait()
        stderr_task.cancel()
        raise RenderError(f"Rendering timed out after {int(timeout)} seconds") from exc
    except BaseException:
        if process.returncode is None:
            process.kill()
            await process.wait()
        stderr_task.cancel()
        raise

    if process.returncode != 0:
        detail = error_message or stderr_text[-1500:] or f"worker exited with code {process.returncode}"
        raise RenderError(detail)
    if not output_path.exists() or output_path.stat().st_size == 0:
        raise RenderError("Render finished but no video file was written")
    await _notify(1.0, "rendering")
    return output_path
