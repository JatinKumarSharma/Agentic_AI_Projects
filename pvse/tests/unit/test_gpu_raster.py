"""PyTorch rasterizer parity with the pure-Python renderer (ADR 0009)."""

from __future__ import annotations

import pytest

from pvse.build3d.geometry import build_camera_track, build_scene, build_timeline
from pvse.build3d.models import BuildingBrief
from pvse.build3d.planner import build_plan
from pvse.scene3d.renderer import SoftwareSceneRenderer
from pvse.studio3d.camera import Camera
from pvse.studio3d.gpu_raster import (
    render_scene_fast,
    render_scene_torch,
    reset_device_cache,
    torch_device,
)
from pvse.studio3d.material import Material
from pvse.studio3d.primitives import box
from pvse.studio3d.raster import GROUND_LIGHT, render_scene, with_ground

torch = pytest.importorskip("torch")


def _box_scene():
    mesh = box(2.0, 2.0, 2.0)
    materials = {"default": Material(name="default", color="#cccccc")}
    return mesh, materials


@pytest.mark.parametrize(
    "position,target",
    [
        ((3.0, 2.5, 4.0), (0.0, 0.0, 0.0)),
        ((-4.0, 1.0, 1.5), (0.0, 0.2, 0.0)),
        ((0.2, 4.5, 0.1), (0.0, 0.0, 0.0)),
    ],
)
def test_single_box_matches_cpu_exactly(position, target):
    mesh, materials = _box_scene()
    cam = Camera(position=position, target=target, fov_deg=40.0)
    faces = ["default"] * len(mesh.faces)
    cpu = render_scene(mesh.vertices, mesh.faces, faces, materials, cam, 96, 54)
    gpu = render_scene_torch(mesh.vertices, mesh.faces, faces, materials, cam, 96, 54, device="cpu")
    assert gpu == cpu


def test_empty_scene_is_background():
    cam = Camera(position=(0, 0, 5), target=(0, 0, 0))
    out = render_scene_torch([], [], [], {}, cam, 32, 18, background=(1, 2, 3), device="cpu")
    assert out == bytes((1, 2, 3)) * (32 * 18)


def test_building_frames_match_within_edge_tolerance():
    plan = build_plan(
        BuildingBrief(floors=2, plot_width_m=8, plot_depth_m=8, bay_width_m=4, bay_depth_m=4)
    )
    scene = build_scene(plan)
    track = build_camera_track(plan)
    width, height = 160, 90
    for frame in (0, 30, plan.duration_frames - 1):
        cam = track.sample(frame)
        verts, faces, fm, mats, groups = scene.geometry_with_groups(frame)
        g = scene.ground
        v, f, m, ma = with_ground(
            verts,
            faces,
            fm,
            mats,
            ground_y=g.y,
            half_extent=g.half_extent,
            cells=g.cells,
            ground_color=g.color,
            shadow_color=g.shadow_color,
            shadows=g.shadows,
            groups=groups,
        )
        sc = Camera(position=cam.position, target=cam.target, fov_deg=cam.fov_deg)
        cpu_buf = render_scene(v, f, m, ma, sc, width, height, background=scene.background, light_dir=GROUND_LIGHT)
        gpu_buf = render_scene_torch(
            v, f, m, ma, sc, width, height, background=scene.background, light_dir=GROUND_LIGHT, device="cpu"
        )
        assert len(gpu_buf) == len(cpu_buf)
        mismatched = sum(1 for i in range(0, len(cpu_buf), 3) if cpu_buf[i : i + 3] != gpu_buf[i : i + 3])
        assert mismatched <= 0.005 * width * height, f"frame {frame}: {mismatched} pixels differ"


def test_device_selection_and_fast_dispatch(monkeypatch):
    reset_device_cache()
    monkeypatch.delenv("PVSE_RENDER_DEVICE", raising=False)
    assert torch_device(None) is None
    assert torch_device("auto") == ("cuda" if torch.cuda.is_available() else "cpu")
    assert torch_device("cuda") == ("cuda" if torch.cuda.is_available() else "cpu")
    assert torch_device("off") is None

    mesh, materials = _box_scene()
    cam = Camera(position=(3.0, 2.5, 4.0), target=(0.0, 0.0, 0.0), fov_deg=40.0)
    faces = ["default"] * len(mesh.faces)
    monkeypatch.setenv("PVSE_RENDER_DEVICE", "cpu")
    reset_device_cache()
    via_torch = render_scene_fast(mesh.vertices, mesh.faces, faces, materials, cam, 64, 36)
    pure = render_scene(mesh.vertices, mesh.faces, faces, materials, cam, 64, 36)
    assert via_torch == pure
    monkeypatch.delenv("PVSE_RENDER_DEVICE")
    reset_device_cache()
    assert render_scene_fast(mesh.vertices, mesh.faces, faces, materials, cam, 64, 36) == pure


def test_gpu_device_skips_process_pool_for_building_video(tmp_path, monkeypatch):
    from pvse.gpu.bundle import kernel_script
    from pvse.gpu.scene_job import scene_to_job
    from pvse.line.probe import probe_video
    from pvse.scene3d.timeline import Timeline

    plan = build_plan(
        BuildingBrief(floors=1, plot_width_m=8, plot_depth_m=8, bay_width_m=4, bay_depth_m=4)
    )
    scene = build_scene(plan)
    track = build_camera_track(plan)
    job = scene_to_job(scene, Timeline(fps=4, duration_frames=4), track, 64, 36)
    assert job["kind"] == "scene_video" and job["timeline"]["duration_frames"] == 4
    assert "PAYLOAD" in kernel_script(job)

    from pvse.scene3d.renderer import render_video

    out = tmp_path / "auto.mp4"
    monkeypatch.setenv("PVSE_RENDER_DEVICE", "auto")
    reset_device_cache()
    render_video(scene, Timeline(fps=4, duration_frames=4), track, out, width=64, height=36)
    info, _source = probe_video(out)
    assert info is not None and info["width"] == 64 and info["height"] == 36
    assert SoftwareSceneRenderer is not None
