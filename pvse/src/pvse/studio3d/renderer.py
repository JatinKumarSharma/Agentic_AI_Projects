"""Frame rendering: still images and ffmpeg-encoded animation videos."""

import os
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from .animation import AnimationClip, sample_pose
from .camera import Camera, camera_from_spec
from .character import CharacterDef, assemble_rest_mesh
from .parallel import (
    ParallelUnavailable,
    default_worker_count,
    frames_per_chunk,
    run_parallel,
)
from .gpu_raster import gpu_device, render_scene_fast
from .pose import Pose
from .png import write_png
from .raster import with_ground
from .skinning import SkinnedMesh, skin_mesh

_CHAR_WORKER: Dict[str, Any] = {}


@dataclass(frozen=True)
class RenderProfile:
    name: str
    width: int
    height: int
    fps: int
    seg: int


PROFILES: Dict[str, RenderProfile] = {
    "draft": RenderProfile("draft", 480, 270, 12, 8),
    "preview": RenderProfile("preview", 640, 360, 24, 12),
    "hd": RenderProfile("hd", 1280, 720, 24, 16),
    "fullhd": RenderProfile("fullhd", 1920, 1080, 24, 20),
    "480p": RenderProfile("480p", 854, 480, 24, 12),
    "720p": RenderProfile("720p", 1280, 720, 24, 16),
    "1080p": RenderProfile("1080p", 1920, 1080, 24, 20),
    "1440p": RenderProfile("1440p", 2560, 1440, 24, 24),
    "2160p": RenderProfile("2160p", 3840, 2160, 24, 28),
}


def get_profile(name: str) -> RenderProfile:
    if name not in PROFILES:
        raise ValueError(f"Unknown render profile: {name}")
    return PROFILES[name]


def _assemble(defn: CharacterDef, seg: int) -> Any:
    return assemble_rest_mesh(defn, seg=seg)


def _skinned_vertices(assembled: Any, defn: CharacterDef, pose: Pose) -> list[Any]:
    skinned = skin_mesh(assembled, defn.skeleton, pose)
    return list(skinned.vertices)


CHARACTER_GROUND_COLOR = "#2c333f"
CHARACTER_SHADOW_COLOR = "#171b23"


def _with_character_ground(verts: Any, assembled: Any, defn: CharacterDef, ground: bool) -> tuple[Any, Any, Any, Any]:
    if not ground:
        return verts, assembled.faces, assembled.face_materials, defn.materials
    return with_ground(
        verts,
        assembled.faces,
        assembled.face_materials,
        defn.materials,
        ground_y=0.0,
        half_extent=max(60.0, defn.height * 20.0),
        cells=24,
        ground_color=CHARACTER_GROUND_COLOR,
        shadow_color=CHARACTER_SHADOW_COLOR,
    )


def render_still(
    defn: CharacterDef,
    pose: Optional[Pose],
    out_path: str,
    camera: Any = None,
    width: int = 640,
    height: int = 360,
    seg: int = 12,
    background: Any = (18, 20, 28),
    ground: bool = False,
) -> str:
    cam: Camera = camera_from_spec(camera, defn.height) if not isinstance(camera, Camera) else camera
    assembled = _assemble(defn, seg)
    active = pose or Pose("rest")
    verts = _skinned_vertices(assembled, defn, active)
    verts, faces, face_materials, materials = _with_character_ground(verts, assembled, defn, ground)
    rgb = render_scene_fast(
        verts, faces, face_materials, materials,
        cam, width, height, background=background,
    )
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    write_png(str(out), width, height, rgb)
    return str(out)


def _ffmpeg_exe() -> str:
    """Find ffmpeg on PATH, via PVSE_FFMPEG, or from the studio's ffmpeg-static package."""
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


def _init_char_worker(
    defn: CharacterDef,
    clip: AnimationClip,
    cam: Camera,
    prof: RenderProfile,
    frames_dir: str,
    ground: bool,
    cancel_event: Any,
) -> None:
    _CHAR_WORKER.clear()
    _CHAR_WORKER.update(
        defn=defn,
        clip=clip,
        cam=cam,
        prof=prof,
        frames_dir=frames_dir,
        ground=ground,
        assembled=_assemble(defn, prof.seg),
        cancel=cancel_event,
    )


def _render_char_chunk(task: tuple[int, int]) -> int:
    start, end = task
    state = _CHAR_WORKER
    cancel = state["cancel"]
    defn = state["defn"]
    clip = state["clip"]
    prof = state["prof"]
    assembled = state["assembled"]
    cam = state["cam"]
    frames_dir = Path(state["frames_dir"])
    written = 0
    for i in range(start, end):
        if cancel.is_set():
            break
        pose = sample_pose(clip, clip.time_at(i))
        verts = _skinned_vertices(assembled, defn, pose)
        frame_verts, frame_faces, frame_materials, frame_mats = _with_character_ground(
            verts, assembled, defn, state["ground"]
        )
        rgb = render_scene_fast(
            frame_verts, frame_faces, frame_materials, frame_mats,
            cam, prof.width, prof.height,
        )
        write_png(str(frames_dir / f"frame_{i:04d}.png"), prof.width, prof.height, rgb)
        written += 1
    return written


def _render_frames_serial(
    defn: CharacterDef,
    clip: AnimationClip,
    assembled: Any,
    cam: Camera,
    prof: RenderProfile,
    frames_dir: Path,
    ground: bool,
    total: int,
    should_cancel: Optional[Callable[[], bool]],
    progress: Optional[Callable[[int, int], None]],
) -> None:
    for i in range(total):
        if should_cancel is not None and should_cancel():
            raise RuntimeError("Render cancelled")
        pose = sample_pose(clip, clip.time_at(i))
        verts = _skinned_vertices(assembled, defn, pose)
        frame_verts, frame_faces, frame_materials, frame_mats = _with_character_ground(verts, assembled, defn, ground)
        rgb = render_scene_fast(
            frame_verts, frame_faces, frame_materials, frame_mats,
            cam, prof.width, prof.height,
        )
        write_png(str(frames_dir / f"frame_{i:04d}.png"), prof.width, prof.height, rgb)
        if progress is not None:
            progress(i + 1, total)


def _render_frames_parallel(
    defn: CharacterDef,
    clip: AnimationClip,
    cam: Camera,
    prof: RenderProfile,
    frames_dir: Path,
    ground: bool,
    total: int,
    should_cancel: Optional[Callable[[], bool]],
    progress: Optional[Callable[[int, int], None]],
) -> None:
    chunk = frames_per_chunk(prof.width, prof.height)
    tasks = [(start, min(start + chunk, total)) for start in range(0, total, chunk)]
    results: Any = run_parallel(
        tasks,
        _render_char_chunk,
        _init_char_worker,
        (defn, clip, cam, prof, str(frames_dir), ground),
        should_cancel=should_cancel,
    )
    done = 0
    try:
        for _, written in results:
            done += written
            if progress is not None:
                progress(done, total)
    finally:
        results.close()


def render_animation(
    defn: CharacterDef,
    clip: AnimationClip,
    out_dir: str,
    profile: str = "preview",
    camera: Any = None,
    should_cancel: Optional[Callable[[], bool]] = None,
    keep_frames: bool = True,
    progress: Optional[Callable[[int, int], None]] = None,
    ground: bool = False,
) -> Dict[str, Any]:
    """Render an animation clip to frames and encode an MP4 with ffmpeg."""
    prof = get_profile(profile)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    frames_dir = out / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    cam: Camera = camera_from_spec(camera, defn.height) if not isinstance(camera, Camera) else camera
    assembled = _assemble(defn, prof.seg)
    fps = clip.fps or prof.fps
    total = clip.frame_count()
    started = time.time()
    parallel = (
        gpu_device() is None
        and default_worker_count() > 1
        and total >= 2 * frames_per_chunk(prof.width, prof.height)
    )
    rendered = False
    if parallel:
        try:
            _render_frames_parallel(
                defn, clip, cam, prof, frames_dir, ground, total, should_cancel, progress
            )
            rendered = True
        except ParallelUnavailable:
            rendered = False
    if not rendered:
        _render_frames_serial(
            defn, clip, assembled, cam, prof, frames_dir, ground, total, should_cancel, progress
        )

    video_path = out / "video.mp4"
    cmd = [
        _ffmpeg_exe(), "-y", "-loglevel", "error",
        "-framerate", str(fps),
        "-i", str(frames_dir / "frame_%04d.png"),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
        "-movflags", "+faststart",
        str(video_path),
    ]
    encode_timeout = max(600.0, total / max(1, fps) * 10.0 + 120.0)
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=encode_timeout)
    except FileNotFoundError as exc:
        raise RuntimeError("ffmpeg was not found on PATH") from exc
    if result.returncode != 0:
        tail = (result.stderr or "").strip().splitlines()[-5:]
        raise RuntimeError("ffmpeg failed: " + " | ".join(tail))
    if not keep_frames:
        for frame_file in frames_dir.glob("frame_*.png"):
            frame_file.unlink()
    seconds = time.time() - started
    return {
        "frames": total,
        "fps": fps,
        "width": prof.width,
        "height": prof.height,
        "profile": prof.name,
        "video_path": str(video_path),
        "seconds": round(seconds, 2),
    }
