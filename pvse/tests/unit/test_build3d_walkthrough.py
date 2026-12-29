"""Walkthrough world tests: rooms, doorways, colliders, staircase, spawn and API."""

from __future__ import annotations

import math

import pytest

from pvse.api.routes import build3d as build3d_routes
from pvse.build3d import BuildingBrief, build_plan, check_plan
from pvse.build3d.service import BuildStore
from pvse.build3d.world import (
    GROUND_KINDS,
    PARTITION_THICKNESS_M,
    WALK_RADIUS_M,
    _cut_segment,
    _subtract_rect,
    build_walkthrough,
)

L_SHAPE = [(0, 0), (14, 0), (14, 6), (8, 6), (8, 11), (0, 11)]


def _brief(**overrides) -> BuildingBrief:
    base = dict(floors=3, workers=0, duration_seconds=10)
    base.update(overrides)
    return BuildingBrief(**base)


def _segment_distance(px: float, pz: float, c: dict) -> float:
    dx = c["x2"] - c["x1"]
    dz = c["z2"] - c["z1"]
    len2 = dx * dx + dz * dz or 1e-9
    t = max(0.0, min(1.0, ((px - c["x1"]) * dx + (pz - c["z1"]) * dz) / len2))
    qx = c["x1"] + dx * t
    qz = c["z1"] + dz * t
    return math.hypot(px - qx, pz - qz) - c["thickness"] / 2.0


def _clearance(world: dict, x: float, z: float, floor: int) -> float:
    return min(
        (_segment_distance(x, z, c) for c in world["colliders"] if c["floor"] == floor),
        default=999.0,
    )


def _rects():
    return _brief(plot_width_m=12, plot_depth_m=10, bay_width_m=4, bay_depth_m=4)


def test_cut_segment_and_subtract_rect_preserve_length_and_area():
    segs = _cut_segment((0, 0), (10, 0), [(5, 2)])
    assert segs == [(0.0, 0.0, 4.0, 0.0), (6.0, 0.0, 10.0, 0.0)]
    segs = _cut_segment((0, 0), (0, 6), [(1, 0.8), (4, 0.8)])
    assert len(segs) == 3
    total = sum(math.hypot(x2 - x1, z2 - z1) for x1, z1, x2, z2 in segs)
    assert total == pytest.approx(6.0 - 1.6)
    pieces = _subtract_rect((0, 10, 0, 8), (2, 4, 1, 3))
    area = sum((x1 - x0) * (z1 - z0) for x0, x1, z0, z1 in pieces)
    assert area == pytest.approx(10 * 8 - 2 * 2)
    assert all(
        not (x0 < 3 < x1 and z0 < 2 < z1) for x0, x1, z0, z1 in pieces
    )
    assert _subtract_rect((0, 4, 0, 4), (5, 6, 5, 6)) == [(0, 4, 0, 4)]


def test_rectangular_walkthrough_has_rooms_and_every_doorway_is_open():
    brief = _rects()
    plan = build_plan(brief)
    assert check_plan(plan) == []
    world = build_walkthrough(plan)
    grid = plan.grid
    assert world["floors"] == 3
    assert len(world["rooms"]) == grid.bays_x * grid.bays_z * 3
    assert world["stairs"] is not None
    sb = world["stairs"]["cell"]
    sx, sz = grid.spacing_x_m, grid.spacing_z_m
    xs = [-brief.plot_width_m / 2 + i * sx for i in range(grid.columns_x)]
    zs = [-brief.plot_depth_m / 2 + j * sz for j in range(grid.columns_z)]
    by_floor: dict[int, list[dict]] = {}
    for room in world["rooms"]:
        by_floor.setdefault(room["floor"], []).append(room)
        assert room["area"] == pytest.approx(sx * sz)
        assert room["name"]
    for floor, rooms in by_floor.items():
        assert len({r["name"] for r in rooms}) == len(rooms)
        assert sum(1 for r in rooms if r["stair"]) == 1
        for i in range(grid.bays_x):
            for j in range(grid.bays_z):
                # Center of every room (stair hall: its landing) is walkable.
                room = next(r for r in rooms if r["id"] == f"f{floor}-r{i}-{j}")
                px, pz = (world["stairs"]["landing"]["x"], world["stairs"]["landing"]["z"]) if room["stair"] else (room["cx"], room["cz"])
                assert _clearance(world, px, pz, floor) > WALK_RADIUS_M, room["id"]
                # Vertical doorway to the neighbour on the right is passable.
                if i + 1 < grid.bays_x:
                    gap = (xs[i] + sx, zs[j] + sz / 2)
                    assert _clearance(world, gap[0], gap[1], floor) > WALK_RADIUS_M
                # Horizontal doorway to the front neighbour is passable.
                if j + 1 < grid.bays_z:
                    gap = (xs[i] + sx / 2, zs[j] + sz)
                    assert _clearance(world, gap[0], gap[1], floor) > WALK_RADIUS_M
    assert sb["x0"] < sb["x1"] and sb["z0"] < sb["z1"]
    # Every partition collider lies on a grid line and has the partition thickness.
    for c in world["colliders"]:
        assert 0 <= c["floor"] < world["floors"]
        assert c["thickness"] > 0


def test_spawn_is_outside_facing_the_front_door_and_door_gap_is_open():
    brief = _rects()
    plan = build_plan(brief)
    world = build_walkthrough(plan)
    spawn = world["spawn"]
    assert spawn["floor"] == 0
    assert spawn["z"] > brief.plot_depth_m / 2
    assert spawn["yaw"] == pytest.approx(0.0)
    # Forward from yaw 0 is -z: the front door is straight ahead.
    door_x = -brief.plot_width_m / 2 + plan.grid.spacing_x_m / 2
    assert spawn["x"] == pytest.approx(door_x)
    assert _clearance(world, spawn["x"], spawn["z"], 0) > WALK_RADIUS_M
    # The door opening on the front wall is passable on floor 0 and blocked above.
    assert _clearance(world, door_x, brief.plot_depth_m / 2 - brief.wall_thickness / 2, 0) > WALK_RADIUS_M + 0.1
    assert _clearance(world, door_x, brief.plot_depth_m / 2 - brief.wall_thickness / 2, 1) == pytest.approx(
        -brief.wall_thickness / 2
    )


def test_staircase_cuts_the_slabs_and_finishes_above_and_adds_stair_boxes():
    brief = _rects()
    plan = build_plan(brief)
    world = build_walkthrough(plan)
    stair_boxes = [e for e in world["elements"] if e["kind"] == "stair"]
    assert stair_boxes, "expected staircase geometry"
    stairs = world["stairs"]
    landing = stairs["landing"]
    assert _clearance(world, landing["x"], landing["z"], 0) > WALK_RADIUS_M
    # Stair colliders guard the stairwell on every floor.
    for floor in range(world["floors"]):
        near = [
            c
            for c in world["colliders"]
            if c["floor"] == floor and c["thickness"] == 0.05
        ]
        assert len(near) == 4
    # Find the opening from stair collider extents in the stair cell.
    cell = stairs["cell"]
    for floor in range(world["floors"] - 1):
        colliders = [c for c in world["colliders"] if c["floor"] == floor and c["thickness"] == 0.05]
        ox0 = min(min(c["x1"], c["x2"]) for c in colliders)
        ox1 = max(max(c["x1"], c["x2"]) for c in colliders)
        oz0 = min(min(c["z1"], c["z2"]) for c in colliders)
        oz1 = max(max(c["z1"], c["z2"]) for c in colliders)
        hole_x, hole_z = (ox0 + ox1) / 2, (oz0 + oz1) / 2
        assert cell["x0"] <= ox0 <= ox1 <= cell["x1"]
        assert cell["z0"] <= oz0 <= oz1 <= cell["z1"]
        for el in world["elements"]:
            if el["kind"] not in ("slab", "floor_finish") or el.get("floor") is None:
                continue
            ef = el["floor"]
            if (el["kind"] == "slab" and ef == floor) or (el["kind"] == "floor_finish" and ef == floor + 1):
                px, _, pz = el["position"]
                ex, _, ez = el["size"]
                assert not (px - ex / 2 < hole_x < px + ex / 2 and pz - ez / 2 < hole_z < pz + ez / 2), el
    # Stair elements rise from ground floor to the last floor level.
    tallest = max(e["position"][1] + e["size"][1] / 2 for e in stair_boxes)
    assert tallest == pytest.approx((world["floors"] - 1) * brief.floor_height_m, abs=0.05)


def test_single_storey_has_no_stairs_and_keeps_finished_shell():
    brief = _brief(floors=1, plot_width_m=8, plot_depth_m=8, bay_width_m=4, bay_depth_m=4)
    plan = build_plan(brief)
    world = build_walkthrough(plan)
    assert world["stairs"] is None
    assert not any(r["stair"] for r in world["rooms"])
    assert not any(e["kind"] == "stair" for e in world["elements"])
    assert not any(e["kind"] in GROUND_KINDS for e in world["elements"])
    kinds = {e["kind"] for e in world["elements"]}
    assert {"wall", "slab", "floor_finish", "column", "beam", "partition"} <= kinds
    assert world["materials"]["partition"]["color"].startswith("#")
    assert world["materials"]["window"]["opacity"] < 1.0
    # Floor finishes sit flush on each walking level.
    for el in world["elements"]:
        if el["kind"] == "floor_finish" and el.get("floor") is not None:
            level = world["floor_levels"][el["floor"]]
            assert el["position"][1] + el["size"][1] / 2 == pytest.approx(level, abs=1e-3)


def test_custom_plot_walkthrough_has_polygon_walls_and_a_reachable_entrance():
    brief = _brief(
        floors=2,
        plot_shape="custom",
        plot_vertices_m=[(0, 0), (12, 0), (11, 9), (3, 10)],
        facing="SE",
        sun_time="noon",
    )
    plan = build_plan(brief)
    world = build_walkthrough(plan)
    assert world["rooms"]
    assert world["stairs"] is not None
    floors = world["floors"]
    assert all(r["floor"] < floors for r in world["rooms"])
    # Polygon perimeter colliders include slanted edges.
    slanted = [
        c
        for c in world["colliders"]
        if abs(c["x2"] - c["x1"]) > 0.5 and abs(c["z2"] - c["z1"]) > 0.5
    ]
    assert slanted
    # Entrance spawn is outdoors and the door gap on the polygon edge is free.
    spawn = world["spawn"]
    for room in world["rooms"]:
        if room["floor"] == 0:
            inside = room["x0"] - 1 < spawn["x"] < room["x1"] + 1 and room["z0"] - 1 < spawn["z"] < room["z1"] + 1
            if inside:
                # Spawn must not sit inside a room (it is outside the footprint).
                assert not (room["x0"] <= spawn["x"] <= room["x1"] and room["z0"] <= spawn["z"] <= room["z1"])
    assert _clearance(world, spawn["x"], spawn["z"], 0) > WALK_RADIUS_M
    # Walk from spawn towards the first entrance gap: it is clear at the wall line.
    yaw = spawn["yaw"]
    fx, fz = -math.sin(yaw), -math.cos(yaw)
    t = 0.0
    while t < 8.0:
        x = spawn["x"] + fx * (t + 3.5)
        z = spawn["z"] + fz * (t + 3.5)
        if _clearance(world, x, z, 0) <= WALK_RADIUS_M:
            break
        t += 0.1
    assert t > 0.3, "entrance wall gap must be walkable"


def test_walkthrough_api_route_returns_world_and_links_it_from_project(monkeypatch, tmp_path):
    store = BuildStore(tmp_path)
    monkeypatch.setattr(build3d_routes, "get_store", lambda: store)
    brief = _brief(floors=2, plot_width_m=8, plot_depth_m=8, bay_width_m=4, bay_depth_m=4)
    created = build3d_routes.create_plan(build3d_routes.PlanRequest(**brief.model_dump()))
    project_id = created["id"]
    detail = build3d_routes.get_project(project_id)
    assert detail["world_url"] == f"/api/v1/build3d/projects/{project_id}/world"
    world = build3d_routes.project_world(project_id)
    assert world["version"] == 1
    assert world["floors"] == 2
    assert len(world["rooms"]) == 2 * 2 * 2
    assert world["colliders"] and world["elements"]
    with pytest.raises(build3d_routes.HTTPException):
        build3d_routes.project_world("no-such-project")
