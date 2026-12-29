"""Transparency in the rasterizers and the X-ray walls option in Building Studio."""

from __future__ import annotations

import pytest

from pvse.build3d import BuildingBrief, build_plan
from pvse.build3d.geometry import XRAY_OPACITY, build_camera_track, build_scene
from pvse.gpu.scene_job import scene_from_job, scene_to_job
from pvse.scene3d.camera import orbit_camera
from pvse.scene3d.primitives import box
from pvse.scene3d.scene import Scene, SceneNode
from pvse.scene3d.renderer import render_frame
from pvse.studio3d.material import Material
from pvse.studio3d.raster import render_scene


def _overlapping_scene(front_opacity: float) -> tuple:
    scene = Scene()
    scene.materials["red"] = Material("red", "#cc3333")
    scene.materials["blue"] = Material("blue", "#3355cc", opacity=front_opacity)
    scene.add(SceneNode(name="back", mesh=box(1, 1, 1), material="red", position=(0, 0, -1.5)))
    scene.add(SceneNode(name="front", mesh=box(2, 2, 0.2), material="blue", position=(0, 0, 1.0)))
    return scene, orbit_camera((0, 0, 0), 6.0, 25.0, 2.0)


def test_material_opacity_round_trip():
    material = Material("glass", "#7fb3d5", opacity=0.35)
    assert Material.from_dict("glass", material.to_dict()).opacity == pytest.approx(0.35)
    assert Material("solid", "#ffffff").opacity == 1.0


def test_python_raster_blends_transparent_face_over_opaque_one():
    scene, camera = _overlapping_scene(0.4)
    vertices, faces, face_materials, materials = scene.geometry(0)
    blended = render_scene(vertices, faces, face_materials, materials, camera, 160, 90)
    scene.materials["blue"].opacity = 1.0
    vertices, faces, face_materials, materials = scene.geometry(0)
    covered = render_scene(vertices, faces, face_materials, materials, camera, 160, 90)
    scene.materials["blue"].opacity = 0.0
    vertices, faces, face_materials, materials = scene.geometry(0)
    hidden = render_scene(vertices, faces, face_materials, materials, camera, 160, 90)
    assert blended != covered
    assert blended != hidden
    assert covered != hidden
    # Pixels covered by the translucent front face are a mix between the blue front and the red back.
    changed = sum(1 for i in range(0, len(blended), 3) if blended[i : i + 3] != hidden[i : i + 3])
    assert changed > 1000
    mixed = [
        i
        for i in range(0, len(blended), 3)
        if blended[i : i + 3] != hidden[i : i + 3] and blended[i : i + 3] != covered[i : i + 3]
    ]
    assert len(mixed) > 1000


def test_torch_raster_matches_python_with_transparency():
    pytest.importorskip("torch")
    from pvse.studio3d.gpu_raster import render_scene_torch

    scene, camera = _overlapping_scene(0.4)
    vertices, faces, face_materials, materials = scene.geometry(0)
    python = render_scene(vertices, faces, face_materials, materials, camera, 160, 90)
    torch_rgb = render_scene_torch(vertices, faces, face_materials, materials, camera, 160, 90, device="cpu")
    assert sum(1 for a, b in zip(python, torch_rgb) if abs(a - b) > 3) == 0


def test_building_xray_makes_shell_translucent_only_when_enabled():
    solid_plan = build_plan(BuildingBrief(floors=1, workers=0, duration_seconds=10))
    solid = build_scene(solid_plan)
    assert not any(name.endswith("_xray") for name in solid.materials)

    plan = build_plan(BuildingBrief(floors=1, workers=0, duration_seconds=10, xray=True))
    assert plan.brief.xray is True
    scene = build_scene(plan)
    wall_nodes = [n for n in scene.nodes if n.material.endswith("_xray")]
    assert wall_nodes, "expected translucent wall nodes"
    assert all(
        n.material[:-5] in {"brick", "concrete", "plaster", "paint", "tile", "roof", "wood"} for n in wall_nodes
    )
    for name, material in scene.materials.items():
        if name.endswith("_xray"):
            assert material.opacity == pytest.approx(XRAY_OPACITY)
        else:
            assert material.opacity == 1.0
    columns = [n for n in scene.nodes if n.material == "concrete"]
    assert columns and not any(n.material.endswith("_xray") for n in columns)

    vertices, faces, face_materials, materials = scene.geometry(plan.duration_frames // 2)
    assert any(materials[name].opacity < 1.0 for name in set(face_materials))

    camera = build_camera_track(plan).sample(plan.duration_frames // 2)
    xray_rgb = render_frame(scene, plan.duration_frames // 2, camera, 160, 90)
    solid_rgb = render_frame(solid, plan.duration_frames // 2, camera, 160, 90)
    assert xray_rgb != solid_rgb


def test_xray_opacity_survives_gpu_job_round_trip():
    plan = build_plan(BuildingBrief(floors=1, workers=0, duration_seconds=10, xray=True))
    scene = build_scene(plan)
    from pvse.build3d.geometry import build_timeline

    job = scene_to_job(scene, build_timeline(plan), build_camera_track(plan), 320, 180)
    rebuilt = scene_from_job(job).scene
    assert any(m.opacity == pytest.approx(XRAY_OPACITY) for m in rebuilt.materials.values())
    assert rebuilt.materials["brick_xray"].opacity == pytest.approx(XRAY_OPACITY)
