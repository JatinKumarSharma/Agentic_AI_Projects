"""Ghost-of-previous-stage opacity keyframes in building scenes."""

from __future__ import annotations

import pytest

from pvse.build3d import BuildingBrief, build_plan
from pvse.build3d.geometry import (
    GHOST_OPACITY,
    build_camera_track,
    build_scene,
    build_timeline,
    ghost_keyframes,
)
from pvse.gpu.scene_job import scene_from_job, scene_to_job
from pvse.scene3d.renderer import render_frame
from pvse.scene3d.scene import sample_opacity


def _plan(ghost: bool):
    return build_plan(BuildingBrief(floors=2, workers=0, ghost=ghost, duration_seconds=10))


def test_sample_opacity_interpolates_and_clamps():
    keys = [(10, 1.0), (20, 0.4), (40, 0.4), (50, 1.0)]
    assert sample_opacity(None, 5) == 1.0
    assert sample_opacity(keys, 0) == 1.0
    assert sample_opacity(keys, 10) == 1.0
    assert sample_opacity(keys, 15) == pytest.approx(0.7)
    assert sample_opacity(keys, 30) == pytest.approx(0.4)
    assert sample_opacity(keys, 45) == pytest.approx(0.7)
    assert sample_opacity(keys, 99) == 1.0
    assert sample_opacity([(0, 2.0), (10, -1.0)], 0) == 1.0
    assert sample_opacity([(0, 2.0), (10, -1.0)], 10) == 0.0


def test_ghost_keyframes_cover_later_stages_only():
    windows = [(0, 19), (20, 39), (40, 59)]
    keys = ghost_keyframes(appear_frame=5, stage_windows=windows)
    edge = 19 // 4
    assert keys[:4] == [(20, 1.0), (20 + edge, GHOST_OPACITY), (39 - edge, GHOST_OPACITY), (39, 1.0)]
    assert len(keys) == 8
    assert keys[4:] == [(40, 1.0), (40 + edge, GHOST_OPACITY), (59 - edge, GHOST_OPACITY), (59, 1.0)]
    assert ghost_keyframes(appear_frame=45, stage_windows=windows) == []
    assert ghost_keyframes(appear_frame=5, stage_windows=[(0, 2), (3, 5)]) == []


def test_ghost_scene_makes_previous_stage_translucent_mid_stage():
    plan = _plan(ghost=True)
    scene = build_scene(plan)
    stage = next(s for s in plan.stages if s.id == "floor2_walls")
    early = next(n for n in scene.nodes if n.visible_from is not None and n.visible_from < stage.frame_start and n.opacity_keyframes)
    assert sample_opacity(early.opacity_keyframes, stage.frame_start) == 1.0
    mid = (stage.frame_start + stage.frame_end) // 2
    assert sample_opacity(early.opacity_keyframes, mid) == pytest.approx(GHOST_OPACITY)
    assert sample_opacity(early.opacity_keyframes, stage.frame_end) == 1.0

    current = next(
        n
        for n in scene.nodes
        if n.visible_from is not None and stage.frame_start <= n.visible_from < stage.frame_end and n.opacity_keyframes
    )
    assert current.opacity_keyframes and all(f >= stage.frame_end for f, _ in current.opacity_keyframes)

    _, _, face_materials, materials = scene.geometry(mid)
    ghosted = [m for m in materials.values() if m.name.endswith(f"@{GHOST_OPACITY:.4f}")]
    assert ghosted and all(m.opacity == pytest.approx(GHOST_OPACITY) for m in ghosted)
    assert set(face_materials) & {m.name for m in ghosted}

    _, _, _, at_start = scene.geometry(stage.frame_start)
    assert not any("@0." in name for name in at_start)

    plain = build_scene(_plan(ghost=False))
    assert all(n.opacity_keyframes is None for n in plain.nodes)
    assert not any("@" in name for name in plain.materials)


def test_ghost_combines_with_xray_and_survives_gpu_round_trip():
    plan = build_plan(BuildingBrief(floors=2, workers=0, xray=True, ghost=True, duration_seconds=10))
    scene = build_scene(plan)
    stage = next(s for s in plan.stages if s.id == "floor2_walls")
    mid = (stage.frame_start + stage.frame_end) // 2
    _, _, _, materials = scene.geometry(mid)
    combined = [m for m in materials.values() if "_xray@" in m.name]
    assert combined
    assert all(m.opacity == pytest.approx(0.3 * GHOST_OPACITY) for m in combined)

    timeline = build_timeline(plan)
    track = build_camera_track(plan)
    job = scene_to_job(scene, timeline, track, 320, 180)
    rebuilt = scene_from_job(job).scene
    original = [n for n in scene.nodes if n.opacity_keyframes][0]
    restored = [n for n in rebuilt.nodes if n.opacity_keyframes][0]
    assert restored.opacity_keyframes == original.opacity_keyframes

    camera = track.sample(mid)
    assert render_frame(scene, mid, camera, 160, 90) == render_frame(rebuilt, mid, camera, 160, 90)

    solid = build_scene(_plan(ghost=False))
    assert render_frame(scene, mid, camera, 160, 90) != render_frame(solid, mid, camera, 160, 90)
