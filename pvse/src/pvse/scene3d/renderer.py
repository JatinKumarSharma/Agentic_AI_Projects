"""Scene renderer protocol, software backend, still and video helpers."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Iterator, Optional, Protocol

from pvse.scene3d.camera import Camera, CameraTrack
from pvse.scene3d.encode import encode_video
from pvse.scene3d.scene import Overlay, Scene
from pvse.scene3d.text import draw_text
from pvse.scene3d.timeline import Timeline
from pvse.studio3d.camera import Camera as StudioCamera
from pvse.studio3d.parallel import (
    ParallelUnavailable,
    default_worker_count,
    frames_per_chunk,
    run_parallel,
)
from pvse.studio3d.gpu_raster import gpu_device, render_scene_fast
from pvse.studio3d.png import write_png
from pvse.studio3d.raster import GROUND_LIGHT, with_ground

_SCENE_WORKER: dict[str, Any] = {}


class SceneRenderer(Protocol):
    def render_frame(
        self, scene: Scene, frame: int, camera: Camera, width: int, height: int
    ) -> bytes: ...


def _apply_overlays(buffer: bytearray, width: int, height: int, overlays: list[Overlay], frame: int) -> None:
    for overlay in overlays:
        if not overlay.active(frame):
            continue
        draw_text(
            buffer,
            width,
            height,
            overlay.text,
            overlay.x,
            overlay.y,
            scale=overlay.scale,
            color=overlay.color,
            background=(10, 12, 18),
        )
        if overlay.subtext:
            draw_text(
                buffer,
                width,
                height,
                overlay.subtext,
                overlay.x,
                overlay.sub_y if overlay.sub_y is not None else overlay.y + 7 * overlay.scale + 18,
                scale=overlay.sub_scale,
                color=(180, 190, 205),
                background=(10, 12, 18),
            )


class SoftwareSceneRenderer:
    """Pure-Python z-buffered rasterizer behind the SceneRenderer protocol."""

    def render_frame(
        self, scene: Scene, frame: int, camera: Camera, width: int, height: int
    ) -> bytes:
        light_dir = tuple(getattr(scene, "light_dir", GROUND_LIGHT))
        if scene.ground is not None:
            vertices, faces, face_materials, materials, groups = scene.geometry_with_groups(frame)
            ground = scene.ground
            vertices, faces, face_materials, materials = with_ground(
                vertices,
                faces,
                face_materials,
                materials,
                ground_y=ground.y,
                half_extent=ground.half_extent,
                cells=ground.cells,
                ground_color=ground.color,
                shadow_color=ground.shadow_color,
                shadows=ground.shadows,
                light_dir=light_dir,
                groups=groups,
            )
        else:
            vertices, faces, face_materials, materials = scene.geometry(frame)
        cam = camera if isinstance(camera, StudioCamera) else StudioCamera(
            position=camera.position, target=camera.target, fov_deg=camera.fov_deg
        )
        rgb = render_scene_fast(
            vertices,
            faces,
            face_materials,
            materials,
            cam,
            width,
            height,
            background=scene.background,
            light_dir=light_dir,
        )
        if scene.overlays:
            buffer = bytearray(rgb)
            _apply_overlays(buffer, width, height, scene.overlays, frame)
            return bytes(buffer)
        return rgb


def render_frame(
    scene: Scene,
    frame: int,
    camera: Camera,
    width: int,
    height: int,
    renderer: Optional[SceneRenderer] = None,
) -> bytes:
    return (renderer or SoftwareSceneRenderer()).render_frame(scene, frame, camera, width, height)


def render_still_scene(
    scene: Scene,
    out_path: Path | str,
    camera: Camera,
    frame: int = 0,
    width: int = 640,
    height: int = 360,
    renderer: Optional[SceneRenderer] = None,
) -> str:
    rgb = render_frame(scene, frame, camera, width, height, renderer)
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    write_png(str(out), width, height, rgb)
    return str(out)


def _init_scene_worker(
    scene: Scene,
    timeline: Timeline,
    camera_track: CameraTrack,
    width: int,
    height: int,
    cancel_event: Any,
) -> None:
    _SCENE_WORKER.clear()
    _SCENE_WORKER.update(
        scene=scene,
        timeline=timeline,
        camera_track=camera_track,
        width=width,
        height=height,
        cancel=cancel_event,
    )


def _render_scene_chunk(task: tuple[int, int]) -> list[bytes]:
    start, end = task
    state = _SCENE_WORKER
    cancel = state["cancel"]
    backend = SoftwareSceneRenderer()
    frames: list[bytes] = []
    for frame in range(start, end):
        if cancel.is_set():
            break
        camera = state["camera_track"].sample(frame)
        frames.append(
            backend.render_frame(state["scene"], frame, camera, state["width"], state["height"])
        )
    return frames


def render_video(
    scene: Scene,
    timeline: Timeline,
    camera_track: CameraTrack,
    out_path: Path | str,
    width: int = 640,
    height: int = 360,
    renderer: Optional[SceneRenderer] = None,
    should_cancel: Optional[Callable[[], bool]] = None,
    on_progress: Optional[Callable[[int, int], None]] = None,
) -> Path:
    backend = renderer or SoftwareSceneRenderer()
    total = timeline.duration_frames

    def frames() -> Iterator[bytes]:
        for frame in range(total):
            if should_cancel is not None and should_cancel():
                raise RuntimeError("Render cancelled")
            camera = camera_track.sample(frame)
            yield backend.render_frame(scene, frame, camera, width, height)
            if on_progress is not None:
                on_progress(frame + 1, total)

    chunk = frames_per_chunk(width, height)
    if renderer is None and gpu_device() is None and default_worker_count() > 1 and total >= 2 * chunk:
        tasks = [(start, min(start + chunk, total)) for start in range(0, total, chunk)]
        results: Any = run_parallel(
            tasks,
            _render_scene_chunk,
            _init_scene_worker,
            (scene, timeline, camera_track, width, height),
            should_cancel=should_cancel,
        )
        try:
            first: Any = next(results, None)
        except ParallelUnavailable:
            first = None
            results = None
        except BaseException:
            results.close()
            raise
        if first is not None and results is not None:
            _, first_frames = first

            def parallel_frames() -> Iterator[bytes]:
                done = 0

                def emit(group: list[bytes]) -> Iterator[bytes]:
                    nonlocal done
                    for rgb in group:
                        done += 1
                        if on_progress is not None:
                            on_progress(done, total)
                        yield rgb

                yield from emit(first_frames)
                for _, group in results:
                    yield from emit(group)

            try:
                return encode_video(parallel_frames(), width, height, timeline.fps, out_path)
            finally:
                results.close()
    return encode_video(frames(), width, height, timeline.fps, out_path)
