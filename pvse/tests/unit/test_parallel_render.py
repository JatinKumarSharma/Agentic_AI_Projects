"""Parallel frame rendering across CPU cores: correctness, fallback and cancellation."""

from __future__ import annotations

from pathlib import Path

import pytest

from pvse.scene3d.camera import Camera, CameraTrack
from pvse.scene3d.primitives import box
from pvse.scene3d.renderer import (
    SoftwareSceneRenderer,
    _init_scene_worker,
    _render_scene_chunk,
    render_video,
)
from pvse.scene3d.scene import Ground, Scene, SceneNode
from pvse.scene3d.timeline import Timeline
from pvse.studio3d import parallel as parallel_mod
from pvse.studio3d.parallel import ParallelUnavailable, run_parallel


def _scene_and_track():
    scene = Scene(ground=Ground(half_extent=30.0, cells=6))
    scene.add(SceneNode("box", box(2, 2, 2), position=(0, 1, 0), visible_from=0))
    track = CameraTrack()
    track.add(0, Camera((6, 5, 8), (0, 1, 0), 50))
    track.add(15, Camera((8, 6, 8), (0, 1, 0), 50))
    return scene, track


def test_worker_count_env(monkeypatch):
    monkeypatch.setenv("PVSE_RENDER_WORKERS", "3")
    assert parallel_mod.default_worker_count() == 3
    monkeypatch.setenv("PVSE_RENDER_WORKERS", "0")
    assert parallel_mod.default_worker_count() == 1
    monkeypatch.delenv("PVSE_RENDER_WORKERS", raising=False)
    assert 1 <= parallel_mod.default_worker_count() <= 8


def test_frames_per_chunk_scales_with_resolution():
    preview = parallel_mod.frames_per_chunk(640, 360)
    hd = parallel_mod.frames_per_chunk(1280, 720)
    fullhd = parallel_mod.frames_per_chunk(1920, 1080)
    assert preview > hd > fullhd >= 1


def test_parallel_chunks_match_serial_frames():
    scene, track = _scene_and_track()
    timeline = Timeline(24, 8)
    tasks = [(0, 4), (4, 8)]
    results = dict(
        run_parallel(
            tasks,
            _render_scene_chunk,
            _init_scene_worker,
            (scene, timeline, track, 96, 64),
            workers=2,
        )
    )
    backend = SoftwareSceneRenderer()
    for start, end in tasks:
        expected = [
            backend.render_frame(scene, frame, track.sample(frame), 96, 64)
            for frame in range(start, end)
        ]
        assert results[(start, end)] == expected


def test_parallel_cancel_raises():
    scene, track = _scene_and_track()
    timeline = Timeline(24, 8)
    tasks = [(0, 4), (4, 8)]
    with pytest.raises(RuntimeError, match="cancelled"):
        list(
            run_parallel(
                tasks,
                _render_scene_chunk,
                _init_scene_worker,
                (scene, timeline, track, 96, 64),
                should_cancel=lambda: True,
                workers=2,
            )
        )


def test_render_video_parallel_progress(tmp_path, monkeypatch):
    monkeypatch.setenv("PVSE_RENDER_WORKERS", "2")
    scene, track = _scene_and_track()
    seen = []
    out = render_video(
        scene,
        Timeline(24, 16),
        track,
        tmp_path / "out.mp4",
        96,
        64,
        on_progress=lambda done, total: seen.append((done, total)),
    )
    assert out.exists() and out.stat().st_size > 0
    assert seen == [(i, 16) for i in range(1, 17)]


def test_pool_start_failure_becomes_unavailable(monkeypatch):
    class _BrokenPool:
        def __init__(self, *args, **kwargs):
            pass

        def submit(self, *args, **kwargs):
            raise EOFError("pool failed to start")

        def shutdown(self, *args, **kwargs):
            pass

    monkeypatch.setattr(parallel_mod, "ProcessPoolExecutor", _BrokenPool)
    with pytest.raises(ParallelUnavailable):
        list(run_parallel([(0, 1)], _render_scene_chunk, _init_scene_worker, (None, None, None, 1, 1), workers=1))


def test_worker_crash_before_first_frame_becomes_unavailable(monkeypatch):
    from concurrent.futures import Future
    from concurrent.futures.process import BrokenProcessPool

    class _CrashPool:
        def __init__(self, *args, **kwargs):
            pass

        def submit(self, *args, **kwargs):
            future: Future = Future()
            future.set_exception(BrokenProcessPool("worker died before answering"))
            return future

        def shutdown(self, *args, **kwargs):
            pass

    monkeypatch.setattr(parallel_mod, "ProcessPoolExecutor", _CrashPool)
    with pytest.raises(ParallelUnavailable):
        list(run_parallel([(0, 1)], _render_scene_chunk, _init_scene_worker, (None, None, None, 1, 1), workers=1))


def test_unimportable_main_uses_fork_or_falls_back(monkeypatch):
    monkeypatch.setattr(parallel_mod, "_main_is_importable", lambda: False)
    if parallel_mod.sys.platform == "win32":
        with pytest.raises(ParallelUnavailable):
            parallel_mod._mp_context()
        return
    scene, track = _scene_and_track()
    results = dict(
        run_parallel(
            [(0, 2)],
            _render_scene_chunk,
            _init_scene_worker,
            (scene, Timeline(24, 2), track, 64, 48),
            workers=1,
        )
    )
    assert len(results[(0, 2)]) == 2


def test_render_video_falls_back_when_pool_unavailable(tmp_path, monkeypatch):
    monkeypatch.setenv("PVSE_RENDER_WORKERS", "2")

    def _unavailable(*args, **kwargs):
        raise ParallelUnavailable("no pool here")

    monkeypatch.setattr("pvse.scene3d.renderer.run_parallel", _unavailable)
    scene, track = _scene_and_track()
    seen = []
    out = render_video(
        scene,
        Timeline(24, 16),
        track,
        tmp_path / "out.mp4",
        96,
        64,
        on_progress=lambda done, total: seen.append((done, total)),
    )
    assert out.exists() and out.stat().st_size > 0
    assert seen[-1] == (16, 16)


def test_character_parallel_frames_match_serial(tmp_path, monkeypatch):
    from pvse.studio3d.animation import make_preset
    from pvse.studio3d.character import build_character
    from pvse.studio3d.renderer import render_animation

    defn = build_character("Hero", height=1.8)
    clip = make_preset("wave", duration=1.5, fps=24)
    assert clip.frame_count() >= 2 * parallel_mod.frames_per_chunk(480, 270)

    monkeypatch.setenv("PVSE_RENDER_WORKERS", "1")
    serial = render_animation(defn, clip, str(tmp_path / "serial"), profile="draft", camera="three_quarter")
    monkeypatch.setenv("PVSE_RENDER_WORKERS", "2")
    seen = []
    parallel = render_animation(
        defn,
        clip,
        str(tmp_path / "parallel"),
        profile="draft",
        camera="three_quarter",
        progress=lambda done, total: seen.append((done, total)),
    )
    assert serial["frames"] == parallel["frames"] == clip.frame_count()
    assert seen[-1] == (clip.frame_count(), clip.frame_count())
    for index in range(clip.frame_count()):
        name = f"frame_{index:04d}.png"
        assert (tmp_path / "serial" / "frames" / name).read_bytes() == (
            tmp_path / "parallel" / "frames" / name
        ).read_bytes()
    assert Path(parallel["video_path"]).exists()
