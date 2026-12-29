"""Tests for the Building Studio vertical (ADR 0006/0007, P2-P3, L3-L4)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pvse.api.routes import build3d as build3d_routes
from pvse.build3d import BuildingBrief, build_plan, check_plan, plan_preview_svg
from pvse.build3d.geometry import build_camera_track, build_scene, render_plan_video, render_stage_stills
from pvse.build3d.line import build_building_line
from pvse.build3d.planner import QUESTIONS, courses_for_floor
from pvse.build3d.service import BuildStore
from pvse.line.runner import LineEngine


def small_brief(**overrides) -> BuildingBrief:
    base = dict(floors=2, plot_width_m=8, plot_depth_m=8, bay_width_m=4, bay_depth_m=4, duration_seconds=10)
    base.update(overrides)
    return BuildingBrief(**base)


def test_default_five_storey_plan_is_valid():
    plan = build_plan(BuildingBrief())
    assert check_plan(plan) == []
    assert plan.brief.floors == 5
    assert plan.grid.columns_x == plan.grid.bays_x + 1
    assert plan.grid.columns_z == plan.grid.bays_z + 1
    assert plan.duration_frames == round(24 * 24)
    ids = [stage.id for stage in plan.stages]
    assert ids[0] == "site" and ids[1] == "foundation" and ids[-1] == "roof"
    for floor in range(1, 6):
        assert f"floor{floor}_structure" in ids
        assert f"floor{floor}_walls" in ids
        assert f"floor{floor}_finish" in ids
    kinds = plan.summary["by_kind"]
    assert kinds["column"] == plan.grid.columns_x * plan.grid.columns_z * 5
    assert kinds["footing"] == plan.grid.columns_x * plan.grid.columns_z
    assert kinds["slab"] == 5
    assert kinds["wall"] > 0
    assert plan.stages[0].frame_start == 0
    assert plan.stages[-1].frame_end == plan.duration_frames - 1
    for stage in plan.stages:
        assert stage.frame_end >= stage.frame_start
    assert all(0 <= e.appear_frame < plan.duration_frames for e in plan.elements)


def test_brick_courses_and_openings():
    brief = BuildingBrief()
    courses = courses_for_floor(brief)
    assert courses >= 4
    plan = build_plan(brief)
    assert plan.courses_per_floor == courses
    # Ground floor front wall has a taller door opening: less solid brick than an upper floor.
    ground = [e for e in plan.elements if e.kind == "wall" and e.floor == 0]
    upper = [e for e in plan.elements if e.kind == "wall" and e.floor == 1]
    volume = lambda items: sum(e.size[0] * e.size[1] * e.size[2] for e in items)
    assert volume(ground) < volume(upper)
    door_gap = [
        e
        for e in ground
        if abs(e.position[2] - (plan.footprint_m[1] / 2 - 0.115)) < 0.05
        and abs(e.position[0] + plan.footprint_m[0] / 2 - plan.grid.spacing_x_m / 2) < 0.4
        and 0.2 < e.position[1] < 2.0
    ]
    assert door_gap == []
    door_lintels = [e for e in plan.elements if e.kind == "lintel" and e.floor == 0]
    assert door_lintels


def test_rule_checks_reject_bad_parameters():
    codes = {issue.code for issue in check_plan(build_plan(BuildingBrief(floor_height_m=2.4)))}
    assert "clear_height" in codes
    codes = {issue.code for issue in check_plan(build_plan(BuildingBrief(plot_width_m=10, bay_width_m=2.0)))}
    assert "bay_size" in codes
    codes = {issue.code for issue in check_plan(build_plan(BuildingBrief(wall_thickness_m=0.45, plot_width_m=8, bay_width_m=2.5)))}
    assert "wall_thickness" in codes


def test_question_layers_and_preview():
    assert [layer["id"] for layer in QUESTIONS] == ["plot", "structure", "materials", "platform", "finishes", "render"]
    svg = plan_preview_svg(build_plan(small_brief()))
    assert svg.startswith("<svg")
    assert "Excavation" in svg
    assert "Floor 2: brick walls" in svg


def test_scene_and_camera_track():
    plan = build_plan(small_brief())
    scene = build_scene(plan)
    assert len([n for n in scene.nodes if n.rig is None]) == len(plan.elements)
    assert len([n for n in scene.nodes if n.rig is not None]) == plan.brief.workers
    assert len(scene.overlays) == len(plan.stages)
    track = build_camera_track(plan)
    assert track.sample(0).position != track.sample(plan.duration_frames - 1).position
    # Before the first stage nothing has appeared; after the last stage everything has.
    early = scene.geometry(0)
    late = scene.geometry(plan.duration_frames - 1)
    assert len(early[1]) < len(late[1])


def test_stills_and_video_render(tmp_path):
    plan = build_plan(small_brief())
    stills = render_stage_stills(plan, tmp_path / "stills", width=240, height=135)
    assert len(stills) == len(plan.stages)
    assert all(Path(p).exists() and Path(p).stat().st_size > 0 for p in stills)
    video = render_plan_video(plan, tmp_path / "build.mp4", width=240, height=135)
    assert video.exists() and video.stat().st_size > 1000


def test_build_api_flow(tmp_path, monkeypatch):
    store = BuildStore(tmp_path / "build3d")
    monkeypatch.setattr(build3d_routes, "get_store", lambda: store)
    catalog = build3d_routes.catalog()
    assert any(p["key"] == "brick_height_mm" for p in catalog["parameters"])

    created = build3d_routes.create_plan(build3d_routes.PlanRequest(**small_brief().model_dump()))
    project_id = created["id"]
    assert created["summary"]["elements"] > 0
    assert created["stages"][0]["id"] == "site"
    assert created["preview_url"].endswith("/preview.svg")

    preview = build3d_routes.project_preview(project_id)
    assert "Excavation" in preview.body.decode("utf-8")

    with_stills = build3d_routes.render_stills(project_id)
    assert len(with_stills["stills"]) == len(created["stages"])
    first = build3d_routes.project_still(project_id, with_stills["stills"][0].rsplit("/", 1)[-1])
    assert Path(first.path).exists()

    job = build3d_routes.start_render(project_id, build3d_routes.RenderRequest(width=160, height=90))
    assert job["status"] in ("queued", "rendering", "completed")
    for _ in range(400):
        status = build3d_routes.render_status(project_id)
        if status["status"] in ("completed", "failed", "cancelled"):
            break
        import time

        time.sleep(0.05)
    assert status["status"] == "completed", status
    detail = build3d_routes.get_project(project_id)
    assert detail["video_url"].endswith("/video")
    video = build3d_routes.project_video(project_id)
    assert Path(video.path).exists()

    deleted = build3d_routes.delete_project(project_id)
    assert deleted == {"deleted": True}
    assert not (tmp_path / "build3d" / "projects" / project_id).exists()
    with pytest.raises(build3d_routes.HTTPException) as excinfo:
        build3d_routes.get_project(project_id)
    assert excinfo.value.status_code == 404


def test_building_line_end_to_end(tmp_path):
    calls = {"n": 0}

    def fake_render(plan, out_path):
        calls["n"] += 1
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(b"fake-mp4" * 100)
        return out_path

    line = build_building_line(fake_render)
    engine = LineEngine(tmp_path / "runs", {line.id: line}, llm_factory=None)
    run = engine.create_run("building", small_brief().model_dump(mode="json"))
    assert run.status == "awaiting_user"
    assert run.current == "plan"
    seen = []
    for _ in range(8):
        if run.status != "awaiting_user" or not run.current:
            break
        rec = next(r for r in run.stations if r.id == run.current)
        seen.append(rec.id)
        run = engine.decide(run.id, rec.id, "approve", token=rec.decision_token)
    assert seen == ["plan", "schedule", "stills"]
    assert run.status == "done"
    assert calls["n"] == 1
    assert [rec.state for rec in run.stations] == ["passed"] * 5

    plan = engine.get_artifact(run.id, "schedule")["plan"]
    assert plan["brief"]["floors"] == 2
    stills = engine.get_artifact(run.id, "stills")
    assert len(stills["stills"]) == len(plan["stages"])
    sheet = engine.get_artifact(run.id, "stills")["contact_sheet_rel"]
    assert (engine.store.run_dir(run.id) / sheet).exists()
    verify = engine.get_artifact(run.id, "verify")
    assert verify["passed"] is True
    assert verify["expected_duration_seconds"] == 10.0


def test_building_line_rejects_invalid_spec(tmp_path):
    line = build_building_line(lambda plan, out: out)
    engine = LineEngine(tmp_path / "runs", {line.id: line}, llm_factory=None)
    run = engine.create_run("building", {"floors": 2, "floor_height_m": 2.4})
    assert run.status == "failed"
    failed = run.stations[0]
    assert any(issue.code == "clear_height" for issue in failed.issues)


def test_ground_plane_and_shadow_render():
    from pvse.scene3d import Camera, Ground, Scene, SceneNode, box, render_frame

    scene = Scene(
        background=(0, 0, 0),
        ground=Ground(half_extent=30, cells=10, color="#ffffff", shadow_color="#0000ff"),
    )
    scene.ensure_material("cube", "#111111")
    scene.add(SceneNode(name="cube", mesh=box(2, 2, 2), position=(0, 1, 0), material="cube"))
    cam = Camera(position=(6.0, 4.0, 8.0), target=(0.0, 1.0, 0.0), fov_deg=50.0)
    rgb = render_frame(scene, 0, cam, 160, 90)
    pixels = [tuple(rgb[i:i + 3]) for i in range(0, len(rgb), 3)]
    shadow = [p for p in pixels if p[2] > 100 and p[0] < 40 and p[1] < 40]
    lit_ground = [p for p in pixels if p[0] > 120 and p[1] > 120 and p[2] > 120]
    assert len(shadow) > 20
    assert len(lit_ground) > 500
    assert pixels[0] == (0, 0, 0)

    scene.ground = None
    plain = render_frame(scene, 0, cam, 160, 90)
    plain_pixels = [tuple(plain[i:i + 3]) for i in range(0, len(plain), 3)]
    assert not any(p[0] > 120 and p[1] > 120 and p[2] > 120 for p in plain_pixels)


def test_near_plane_clipping_keeps_close_ground():
    from pvse.scene3d import Camera, Ground, Scene, render_frame

    scene = Scene(
        background=(0, 0, 0),
        ground=Ground(half_extent=30, cells=10, color="#ffffff", shadow_color="#000000"),
    )
    cam = Camera(position=(0.0, 0.5, 0.0), target=(0.0, 0.5, -5.0), fov_deg=50.0)
    rgb = render_frame(scene, 0, cam, 160, 90)
    o = ((89 * 160) + 80) * 3
    pixel = tuple(rgb[o:o + 3])
    assert pixel[0] > 100 and pixel[1] > 100 and pixel[2] > 100


def test_final_reveal_camera_frames_the_whole_building():
    from pvse.scene3d import Camera
    from pvse.studio3d.math3d import mat_mul, transform4

    plan = build_plan(BuildingBrief())
    track = build_camera_track(plan)
    cam = track.sample(plan.duration_frames - 1)
    cam_obj = Camera(position=cam.position, target=cam.target, fov_deg=cam.fov_deg)
    vp = mat_mul(cam_obj.projection_matrix(16.0 / 9.0), cam_obj.view_matrix())
    top = transform4(vp, (0.0, plan.total_height_m, 0.0))
    ny = top[1] / top[3]
    assert -1.0 < ny < 1.0
    base = transform4(vp, (0.0, 0.0, 0.0))
    assert -1.0 < base[1] / base[3] < 1.0
    w, d = plan.footprint_m
    for x in (-w / 2.0, w / 2.0):
        for z in (-d / 2.0, d / 2.0):
            for y in (0.0, plan.total_height_m):
                p = transform4(vp, (x, y, z))
                assert -0.95 < p[0] / p[3] < 0.95
                assert -0.95 < p[1] / p[3] < 0.95


def test_wall_stages_cut_to_a_brick_close_up():
    plan = build_plan(BuildingBrief())
    track = build_camera_track(plan)

    def distance(cam):
        return sum((a - b) ** 2 for a, b in zip(cam.position, cam.target)) ** 0.5

    wall = next(s for s in plan.stages if "wall" in s.kinds and s.floor == 0)
    close = track.sample((wall.frame_start + wall.frame_end) // 2)
    wide = track.sample(wall.frame_start)
    assert distance(close) < 6.0 < distance(wide)
    assert close.target[1] == pytest.approx(plan.brief.floor_height_m * 0.5)
    w, d = plan.footprint_m
    assert abs(close.target[0]) <= w / 2.0 and abs(close.target[2]) <= d / 2.0
    structure = next(s for s in plan.stages if "column" in s.kinds)
    assert distance(track.sample((structure.frame_start + structure.frame_end) // 2)) > 10.0


def test_building_resolution_choice_controls_render_size(tmp_path, monkeypatch):
    from pvse.build3d import line as line_mod
    from pvse.build3d.planner import QUESTIONS

    keys = [q["key"] for layer in QUESTIONS for q in layer["questions"]]
    assert "resolution" in keys
    assert BuildingBrief().resolution == "preview"
    captured = {}

    def fake_video(scene, timeline, track, out_path, width=0, height=0):
        captured["size"] = (width, height)
        Path(out_path).write_bytes(b"x")
        return Path(out_path)

    monkeypatch.setattr(line_mod, "render_video", fake_video)
    plan = build_plan(
        BuildingBrief(floors=1, plot_width_m=8, plot_depth_m=8, duration_seconds=10, resolution="fullhd")
    )
    line_mod._default_render(plan, tmp_path / "v.mp4")
    assert captured["size"] == (1920, 1080)

    plan_hd = build_plan(
        BuildingBrief(floors=1, plot_width_m=8, plot_depth_m=8, duration_seconds=10, resolution="hd")
    )
    line_mod._default_render(plan_hd, tmp_path / "v2.mp4")
    assert captured["size"] == (1280, 720)
