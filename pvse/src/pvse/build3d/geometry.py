"""Turns a ConstructionPlan into a scene3d scene, camera track, stills and video."""

from __future__ import annotations

import threading
from math import cos, radians, sin
from pathlib import Path
from typing import Any, Callable, Optional

from pvse.build3d.models import ConstructionPlan
from pvse.build3d.planner import MATERIALS, PALETTE_BACKGROUNDS, effective_materials
from pvse.scene3d import (
    CameraTrack,
    Ground,
    Overlay,
    Scene,
    SceneNode,
    Timeline,
    box,
    orbit_camera,
    render_still_scene,
    render_video,
)

XRAY_KINDS = {"wall", "lintel", "finish", "parapet"}
XRAY_OPACITY = 0.3
GHOST_OPACITY = 0.35
GHOST_RAMP_FRAMES = 6


def ghost_keyframes(
    appear_frame: int,
    stage_windows: list[tuple[int, int]],
    ramp: int = GHOST_RAMP_FRAMES,
    opacity: float = GHOST_OPACITY,
) -> list[tuple[int, float]]:
    """Fade elements built before a stage to translucent while that stage is being built."""
    keyframes: list[tuple[int, float]] = []
    for start, end in stage_windows:
        if appear_frame >= start:
            continue
        span = end - start
        if span < 4:
            continue
        edge = min(ramp, max(1, span // 4))
        keyframes.extend([(start, 1.0), (start + edge, opacity), (end - edge, opacity), (end, 1.0)])
    return keyframes
DEFAULT_STILL_SIZE = (640, 360)
DEFAULT_VIDEO_SIZE = (640, 360)
PALETTE_GROUNDS = {
    "daylight": ("#6d7b66", "#3d473c"),
    "dusk": ("#3a3f4a", "#23262e"),
    "blueprint": ("#1b3350", "#12243a"),
}


def build_scene(plan: ConstructionPlan) -> Scene:
    background = PALETTE_BACKGROUNDS.get(plan.brief.palette, PALETTE_BACKGROUNDS["daylight"])
    ground_color, shadow_color = PALETTE_GROUNDS.get(plan.brief.palette, PALETTE_GROUNDS["daylight"])
    sun = (plan.summary or {}).get("sun") or {}
    light_dir = tuple(sun.get("light_dir") or (-0.4, 0.8, 0.7))
    scene = Scene(
        background=background,
        ground=Ground(color=ground_color, shadow_color=shadow_color),
        light_dir=light_dir,
    )
    palette = effective_materials(plan.brief)
    for name, color in palette.items():
        scene.ensure_material(name, color)
    unit = box(1.0, 1.0, 1.0)
    xray = plan.brief.xray
    stage_windows = [(s.frame_start, s.frame_end) for s in plan.stages]
    for element in plan.elements:
        material_name = element.material
        if xray and element.kind in XRAY_KINDS:
            material_name = f"{element.material}_xray"
            scene.ensure_material(material_name, palette.get(element.material, "#cccccc"), opacity=XRAY_OPACITY)
        keyframes = (
            ghost_keyframes(element.appear_frame, stage_windows) if plan.brief.ghost else None
        )
        scene.add(
            SceneNode(
                name=element.id,
                mesh=unit,
                position=element.position,
                rotation=(0.0, element.rotation_y, 0.0),
                scale=element.size,
                material=material_name,
                visible_from=element.appear_frame,
                stage=element.stage,
                opacity_keyframes=keyframes,
            )
        )
    from .workers import add_workers

    add_workers(scene, plan)
    for stage in plan.stages:
        scene.overlays.append(
            Overlay(
                text=stage.label,
                frame_from=stage.frame_start,
                frame_until=stage.frame_end,
                subtext=f"DAY {stage.day_start} - {stage.day_end}",
            )
        )
    return scene


def build_timeline(plan: ConstructionPlan) -> Timeline:
    return Timeline(fps=plan.fps, duration_frames=plan.duration_frames)


def build_camera_track(plan: ConstructionPlan) -> CameraTrack:
    w, d = plan.footprint_m
    h = plan.total_height_m
    radius = max(w, d) * 1.45 + h * 0.35
    floor_height = plan.brief.floor_height_m
    track = CameraTrack()
    stages = plan.stages
    for index, stage in enumerate(stages):
        progress = (index + 0.5) / max(1, len(stages))
        target_y = min(h * 0.55, 1.0 + progress * h * 0.75)
        height = 2.5 + progress * h * 0.55
        angle_start = -35.0 + index * 18.0
        angle_end = angle_start + 28.0
        if "wall" in stage.kinds and stage.frame_end - stage.frame_start >= 8:
            split = stage.frame_start + (stage.frame_end - stage.frame_start) // 2
            angle_mid = (angle_start + angle_end) / 2.0
            track.add(
                stage.frame_start,
                orbit_camera((0.0, target_y, 0.0), radius, angle_start, height, fov_deg=42.0),
            )
            track.add(
                split - 1,
                orbit_camera((0.0, target_y, 0.0), radius, angle_mid, height, fov_deg=42.0),
            )
            corner_y = (stage.floor or 0) * floor_height + floor_height * 0.5
            dx, dz = sin(radians(angle_mid)), cos(radians(angle_mid))
            corner = (
                (w / 2.0 - 0.4) * (1.0 if dx >= 0 else -1.0),
                corner_y,
                (d / 2.0 - 0.4) * (1.0 if dz >= 0 else -1.0),
            )
            close_radius = max(3.5, min(w, d) * 0.42)
            track.add(
                split,
                orbit_camera(corner, close_radius, angle_mid - 16.0, 0.9, fov_deg=42.0),
            )
            track.add(
                stage.frame_end,
                orbit_camera(corner, close_radius, angle_mid + 16.0, 0.9, fov_deg=42.0),
            )
        else:
            track.add(stage.frame_start, orbit_camera((0.0, target_y, 0.0), radius, angle_start, height, fov_deg=42.0))
            track.add(stage.frame_end, orbit_camera((0.0, target_y, 0.0), radius, angle_end, height, fov_deg=42.0))
    final_frame = max(0, plan.duration_frames - 1)
    track.add(final_frame, orbit_camera((0.0, h * 0.5, 0.0), radius * 1.3, 20.0, 4.0 + h * 0.5, fov_deg=42.0))
    return track


def render_stage_stills(
    plan: ConstructionPlan,
    out_dir: Path,
    width: int = DEFAULT_STILL_SIZE[0],
    height: int = DEFAULT_STILL_SIZE[1],
) -> list[str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    scene = build_scene(plan)
    track = build_camera_track(plan)
    paths: list[str] = []
    for stage in plan.stages:
        frame = min(stage.frame_end, max(stage.frame_start, (stage.frame_start + stage.frame_end) // 2))
        path = out_dir / f"stage_{stage.id}.png"
        render_still_scene(scene, path, track.sample(frame), frame=frame, width=width, height=height)
        paths.append(str(path))
    return paths


def render_plan_video(
    plan: ConstructionPlan,
    out_path: Path,
    width: int = DEFAULT_VIDEO_SIZE[0],
    height: int = DEFAULT_VIDEO_SIZE[1],
    on_progress: Optional[Callable[[int, int], None]] = None,
    should_cancel: Optional[Callable[[], bool]] = None,
) -> Path:
    scene = build_scene(plan)
    timeline = build_timeline(plan)
    track = build_camera_track(plan)
    return render_video(
        scene,
        timeline,
        track,
        out_path,
        width=width,
        height=height,
        on_progress=on_progress,
        should_cancel=should_cancel,
    )


class RenderJob:
    def __init__(self, job_id: str, plan: ConstructionPlan, out_path: Path, width: int, height: int):
        self.id = job_id
        self.plan = plan
        self.out_path = out_path
        self.width = width
        self.height = height
        self.status = "queued"
        self.progress = 0
        self.total = plan.duration_frames
        self.error: str | None = None
        self.backend = "local"
        self.note: str | None = None
        self.cancelled = False
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def cancel(self) -> None:
        self.cancelled = True

    def _run_remote_if_enabled(self) -> bool:
        from pvse.gpu import config as gpu_config
        from pvse.gpu.dispatcher import RemoteRenderCancelled, RemoteRenderError, render_building_remote

        mode = gpu_config.effective_mode()
        usable, _reason = gpu_config.can_use_remote()
        if mode == "off" or not (usable or mode == "kaggle"):
            return False
        try:
            result = render_building_remote(
                self.plan,
                self.out_path,
                self.width,
                self.height,
                on_progress=self._progress,
                should_cancel=lambda: self.cancelled,
                allow_local=(mode != "kaggle"),
            )
        except RemoteRenderCancelled:
            self.status = "cancelled"
            return True
        except RemoteRenderError as exc:
            if mode == "kaggle":
                raise
            self.note = f"Kaggle GPU render failed ({exc}); rendered locally."
            return False
        self.backend = str(result.get("backend") or "local")
        if result.get("fallback_reason"):
            self.note = f"Kaggle GPU render failed ({result['fallback_reason']}); rendered locally."
        if self.cancelled:
            self.status = "cancelled"
        else:
            self.status = "completed"
            self.progress = self.total
        return True

    def _run(self) -> None:
        self.status = "rendering"
        try:
            if self._run_remote_if_enabled():
                return
            render_plan_video(
                self.plan,
                self.out_path,
                width=self.width,
                height=self.height,
                on_progress=self._progress,
                should_cancel=lambda: self.cancelled,
            )
            if self.cancelled:
                self.status = "cancelled"
            else:
                self.status = "completed"
                self.progress = self.total
        except Exception as exc:  # noqa: BLE001
            if self.cancelled:
                self.status = "cancelled"
            else:
                self.status = "failed"
                self.error = str(exc)

    def _progress(self, done: int, total: int) -> None:
        self.progress = done
        self.total = total

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "status": self.status,
            "progress": self.progress,
            "total_frames": self.total,
            "error": self.error,
            "backend": self.backend,
            "note": self.note,
        }
