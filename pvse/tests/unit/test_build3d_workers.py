"""Tests for construction workers in Building Studio scenes."""

from __future__ import annotations

import io
import tarfile

import pytest

from pvse.build3d import BuildingBrief, build_plan
from pvse.build3d.geometry import build_camera_track, build_scene, build_timeline
from pvse.build3d.planner import CATALOG, QUESTIONS
from pvse.build3d.workers import WORKER_MATERIALS, add_workers, worker_character, worker_paths
from pvse.gpu.bundle import make_bundle
from pvse.gpu.scene_job import scene_from_job, scene_to_job
from pvse.scene3d.renderer import render_frame


def small_plan(**overrides):
    base = dict(floors=1, plot_width_m=10, plot_depth_m=8, bay_width_m=5, bay_depth_m=4, duration_seconds=10)
    base.update(overrides)
    return build_plan(BuildingBrief(**base))


def test_worker_question_and_brief_field():
    plan = small_plan()
    assert plan.brief.workers == 4
    assert any(q.get("key") == "workers" for layer in QUESTIONS for q in layer["questions"])
    assert any(item["key"] == "workers" for item in CATALOG)
    with pytest.raises(ValueError):
        BuildingBrief(workers=99)


def test_scene_contains_walking_workers_outside_plot():
    plan = small_plan(workers=4)
    scene = build_scene(plan)
    workers = [n for n in scene.nodes if n.rig is not None]
    assert len(workers) == 4
    half_w, half_d = plan.brief.plot_width_m / 2, plan.brief.plot_depth_m / 2
    for node in workers:
        assert node.is_visible(0) and node.is_visible(plan.duration_frames - 1)
        for frame in (0, 20):
            (x, z), _yaw, _travel = node.rig.world_pose(frame)
            assert abs(x) > half_w or abs(z) > half_d
        mesh = node.rig.sample(0)
        assert mesh.faces and set(mesh.face_materials) <= set(WORKER_MATERIALS)
        assert "helmet" in set(mesh.face_materials)
        assert set(mesh.face_materials) <= set(scene.materials)
    first = workers[0]
    assert first.rig.world_pose(0)[0] != first.rig.world_pose(40)[0]
    assert first.rig.sample(0).vertices != first.rig.sample(9).vertices


def test_zero_workers_adds_none():
    plan = small_plan(workers=0)
    scene = build_scene(plan)
    assert not any(n.rig is not None for n in scene.nodes)


def test_worker_count_is_capped():
    scene = build_scene(small_plan(workers=0))
    nodes = add_workers(scene, build_plan(BuildingBrief(floors=1, workers=12)), count=40)
    assert len(nodes) == 12
    paths = worker_paths(10, 8, 6)
    assert len(paths) == 6
    assert paths[0] != paths[4]


def test_worker_face_materials_reach_scene_geometry_and_render():
    plan = small_plan(workers=2)
    scene = build_scene(plan)
    vertices, faces, face_materials, materials = scene.geometry(15)
    assert len(faces) == len(face_materials)
    assert {"helmet", "shirt", "pants"} <= set(face_materials)
    assert all(name in materials for name in face_materials)
    camera = build_camera_track(plan).sample(15)
    rgb = render_frame(scene, 15, camera, 160, 90)
    assert len(rgb) == 160 * 90 * 3
    assert len(set(rgb)) > 3


def test_worker_rig_survives_gpu_job_round_trip():
    plan = small_plan(workers=3)
    scene = build_scene(plan)
    timeline = build_timeline(plan)
    track = build_camera_track(plan)
    job = scene_to_job(scene, timeline, track, 320, 180)
    rebuilt = scene_from_job(job).scene
    original = [n for n in scene.nodes if n.rig is not None]
    restored = [n for n in rebuilt.nodes if n.rig is not None]
    assert len(restored) == len(original) == 3
    assert restored[0].rig.sample(25).vertices == original[0].rig.sample(25).vertices
    assert restored[0].rig.sample(25).face_materials == original[0].rig.sample(25).face_materials

    bundle = make_bundle(job)
    with tarfile.open(fileobj=io.BytesIO(bundle), mode="r:gz") as tar:
        names = set(tar.getnames())
    assert "pvse/scene3d/rig.py" in names
    assert "pvse/studio3d/skinning.py" in names


def test_worker_character_has_hard_hat_and_no_unused_parts():
    character = worker_character()
    ids = {part["id"] for part in character["parts"]}
    assert {"helmet", "helmet_brim", "head", "torso", "l_thigh", "r_thigh"} <= ids
    assert not ({"hair", "nose", "eye_l", "eye_r"} & ids)
