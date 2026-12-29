"""Temporal activity implementations for render workflows.

Activities are the actual work units that execute in workers.
They can fail and be retried independently of the workflow.

When the optional `temporalio` package is not installed, the functions still
run as ordinary async functions, they are just not registered as Temporal
activities.
"""

import asyncio
import json
import os
import subprocess
import tempfile
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, TypeVar

try:
    from temporalio import activity
    TEMPORAL_AVAILABLE = True
except ImportError:
    TEMPORAL_AVAILABLE = False
    activity = None  # type: ignore[assignment]

F = TypeVar("F", bound=Callable[..., Any])


def _defn(fn: F) -> F:
    if TEMPORAL_AVAILABLE:
        return activity.defn(fn)
    return fn


# Import our renderer adapters
from pvse.renderer.registry import create_default_registry
from pvse.renderer.interface import RenderProfile


def _render_output_dir() -> Path:
    return Path(os.environ.get("PVSE_RENDER_OUTPUT_DIR", "/data/renders"))


def _as_dict(input: Any) -> Dict[str, Any]:
    if isinstance(input, dict):
        return input
    if is_dataclass(input) and not isinstance(input, type):
        return asdict(input)
    return {}


@_defn
async def compile_scene_activity(input: Dict[str, Any]) -> Dict[str, Any]:
    """Compile VSDL scene to renderer-specific IR."""
    input = _as_dict(input)
    job_id = input.get("job_id", "")
    scene_data = input.get("scene_data", {})
    renderer_id = input.get("renderer_id", "remotion")

    registry = create_default_registry()
    adapter = registry.get(renderer_id)
    if not adapter:
        raise ValueError(f"Renderer not found: {renderer_id}")

    # Resolve assets (simplified)
    def asset_resolver(asset_id: str, version: str) -> str:
        return f"/assets/{asset_id}/{version}"

    compiled = adapter.compile(scene_data, asset_resolver)
    return compiled


@_defn
async def render_scene_activity(input: Dict[str, Any]) -> Dict[str, Any]:
    """Execute render via renderer adapter."""
    input = _as_dict(input)
    job_id = input.get("job_id", "")
    compiled = input.get("compiled", {})
    profile = input.get("profile", {})
    renderer_id = input.get("renderer_id", "remotion")

    registry = create_default_registry()
    adapter = registry.get(renderer_id)
    if not adapter:
        raise ValueError(f"Renderer not found: {renderer_id}")

    render_profile = RenderProfile(**profile)

    with tempfile.TemporaryDirectory() as tmpdir:
        output_dir = Path(tmpdir)
        result = await adapter.render_final(
            job_id=job_id,
            compiled=compiled,
            profile=render_profile,
            output_dir=output_dir,
        )

        output_uri: Optional[str] = None
        # Copy to persistent storage
        if result.status == "completed" and result.output_uri:
            output_path = Path(result.output_uri)
            final_path = _render_output_dir() / f"{job_id}.mp4"
            final_path.parent.mkdir(parents=True, exist_ok=True)
            import shutil
            shutil.copy2(output_path, final_path)
            output_uri = str(final_path)
        else:
            output_uri = result.output_uri

        return {
            "status": result.status,
            "output_uri": output_uri,
            "frames_rendered": result.frames_rendered,
            "duration_seconds": result.duration_seconds,
            "errors": result.errors,
        }


@_defn
async def concatenate_videos_activity(input: Dict[str, Any]) -> Dict[str, Any]:
    """Concatenate multiple scene videos into final output using ffmpeg."""
    input = _as_dict(input)
    project_id = input.get("project_id", "")
    scene_uris = input.get("scene_uris", [])

    if not scene_uris:
        raise ValueError("No scene URIs provided")

    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir_path = Path(tmpdir)
        concat_file = tmpdir_path / "concat.txt"

        # Write concat list
        with open(concat_file, "w") as f:
            for uri in scene_uris:
                f.write(f"file '{uri}'\n")

        output_path = _render_output_dir() / f"{project_id}_final.mp4"
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # Run ffmpeg concat
        cmd = [
            "ffmpeg", "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", str(concat_file),
            "-c", "copy",
            str(output_path),
        ]
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await proc.communicate()
        if proc.returncode != 0:
            raise RuntimeError(f"ffmpeg concat failed: {stderr.decode()}")

        return {"output_uri": str(output_path)}


__all__ = [
    "compile_scene_activity",
    "render_scene_activity",
    "concatenate_videos_activity",
]
