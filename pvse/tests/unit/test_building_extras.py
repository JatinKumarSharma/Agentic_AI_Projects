"""Tests for Building Studio extras: direction/sunlight, irregular plots,
brick dimensions, material colours and house services (MEP + fixtures)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from pvse.api.routes import build3d as build3d_routes
from pvse.build3d import BuildingBrief, ServiceSpec, build_plan, check_plan, plan_preview_svg
from pvse.build3d.geometry import build_scene
from pvse.build3d.service import BuildStore
from pvse.build3d.sun import solar_position, sun_for_brief

L_SHAPE = [(0, 0), (14, 0), (14, 6), (8, 6), (8, 11), (0, 11)]


def small_brief(**overrides) -> BuildingBrief:
    base = dict(floors=2, plot_width_m=8, plot_depth_m=8, bay_width_m=4, bay_depth_m=4, duration_seconds=10)
    base.update(overrides)
    return BuildingBrief(**base)


def test_sun_position_and_facing_change_light_direction():
    north = sun_for_brief("N", "morning", 23.5)
    south = sun_for_brief("S", "morning", 23.5)
    # Solar azimuth is the same; facing rotates the house relative to the sun.
    assert north["azimuth_deg"] == south["azimuth_deg"]
    assert north["light_dir"] != south["light_dir"]
    # Morning sun in the northern tropics sits in the east-southeast: a north-facing
    # front has its right (east) and back (south) facades lit.
    assert north["light_dir"][0] > 0 and north["light_dir"][2] < 0
    assert "right" in north["lit_facades"] and "back" in north["lit_facades"]
    # Turning the same house to face south puts the morning sun on its front.
    assert south["light_dir"][2] > 0
    assert "front" in south["lit_facades"]
    assert "facade" in north["summary"].lower()

    noon_az, noon_el = solar_position(23.5, 12.5)
    afternoon_az, _ = solar_position(23.5, 15.0)
    assert 150 < noon_az < 210
    assert afternoon_az > noon_az
    assert noon_el > 60

    plan = build_plan(small_brief(facing="W", sun_time="evening"))
    assert plan.summary["sun"]["facing"] == "W"
    assert plan.summary["sun"]["sun_time"] == "evening"
    scene = build_scene(plan)
    assert tuple(scene.light_dir) == tuple(plan.summary["sun"]["light_dir"])


def test_brick_dimensions_drive_wall_thickness_and_estimate():
    default = BuildingBrief()
    assert default.wall_thickness == pytest.approx(0.23)
    wide = BuildingBrief(brick_length_mm=300, brick_width_mm=150, brick_height_mm=100)
    assert wide.wall_thickness == pytest.approx(0.30)
    explicit = BuildingBrief(brick_length_mm=300, wall_thickness_m=0.2)
    assert explicit.wall_thickness == pytest.approx(0.20)
    with pytest.raises(ValidationError):
        BuildingBrief(brick_length_mm=150, brick_width_mm=200)

    thin = build_plan(small_brief(brick_length_mm=230, brick_width_mm=115, brick_height_mm=75))
    tall = build_plan(small_brief(brick_length_mm=300, brick_width_mm=115, brick_height_mm=100))
    assert thin.summary["brick_mm"] == {"length": 230, "width": 115, "height": 75, "mortar": 10}
    assert tall.summary["bricks_estimate"]["per_course"] < thin.summary["bricks_estimate"]["per_course"]
    assert tall.courses_per_floor < thin.courses_per_floor
    assert tall.summary["wall_thickness_m"] == pytest.approx(0.3)
    assert check_plan(tall) == []


def test_custom_irregular_plot_plan():
    brief = small_brief(plot_shape="custom", plot_vertices_m=L_SHAPE, facing="SE", sun_time="noon")
    assert brief.plot_width_m == pytest.approx(14.0)
    assert brief.plot_depth_m == pytest.approx(11.0)
    plan = build_plan(brief)
    assert check_plan(plan) == []
    assert plan.brief.plot_shape == "custom"
    assert plan.summary["plot_area_m2"] == pytest.approx(124.0)
    # The L-shape notch must stay empty: the top-right cell outside the polygon has no slab.
    slabs = [e for e in plan.elements if e.kind == "slab"]
    assert slabs
    for slab in slabs:
        assert slab.position[0] < 4.5 or slab.position[2] > 1.5 or slab.position[2] < -0.8
    # Slanted/rotated wall panels use rotation_y, and walls exist on all floors.
    walls = [e for e in plan.elements if e.kind == "wall"]
    assert walls and any(abs(e.rotation_y) > 1e-6 for e in walls)
    assert all(e.floor in (0, 1) for e in walls)
    assert plan.stages[0].id == "site" and plan.stages[-1].id == "roof"
    svg = plan_preview_svg(plan)
    assert svg.startswith("<svg") or "<svg" in svg

    with pytest.raises(ValidationError):
        BuildingBrief(plot_shape="custom", plot_vertices_m=[(0, 0), (12, 12), (12, 0), (0, 12)])
    with pytest.raises(ValidationError):
        BuildingBrief(plot_shape="custom", plot_vertices_m=[(0, 0), (4, 0), (4, 4)])
    with pytest.raises(ValidationError):
        BuildingBrief(plot_shape="custom")


def test_material_colours_and_services():
    services = {
        "door": ServiceSpec(enabled=True, type="steel", units=2, unit="count", color="#663311"),
        "window": ServiceSpec(enabled=True, units=0, unit="count"),
        "eave": ServiceSpec(enabled=True),
        "grill": ServiceSpec(enabled=True),
        "lighting": ServiceSpec(enabled=True, units=2, unit="count", color="#fff2aa"),
        "electrical": ServiceSpec(enabled=True, units=3, unit="count", color="#cc2222"),
        "electric_unit": ServiceSpec(enabled=True, type="three_phase_meter", units=1, unit="count"),
        "plumbing": ServiceSpec(enabled=True, units=20, unit="metres"),
        "duct": ServiceSpec(enabled=True, units=2, unit="count"),
        "drain": ServiceSpec(enabled=True, type="septic_tank", units=3000, unit="litres"),
        "water_storage": ServiceSpec(enabled=True, type="rainwater_harvesting", units=1500, unit="litres"),
        "gas_pipeline": ServiceSpec(enabled=True, type="cylinder_bank", units=2, unit="count"),
        "overhead_tank": ServiceSpec(enabled=True, units=1000, unit="litres", color="#227744"),
    }
    brief = small_brief(colors={"brick": "#cc4433"}, services=services)
    plan = build_plan(brief)
    assert check_plan(plan) == []
    kinds = {e.kind for e in plan.elements}
    expected = {
        "door", "window", "eave", "grill", "lighting", "electrical", "electric_unit",
        "plumbing", "duct", "drain", "water", "gas_pipeline", "overhead_tank",
    }
    assert expected <= kinds
    stage_ids = [stage.id for stage in plan.stages]
    assert "mep" in stage_ids and "fixtures" in stage_ids
    assert plan.summary["services"]["door"]["type"] == "steel"
    assert plan.summary["services"]["door"]["color"] == "#663311"
    assert plan.summary["services"]["plumbing"]["units"] == 20
    assert plan.summary["services"]["plumbing"]["unit"] == "metres"

    scene = build_scene(plan)
    assert scene.materials["brick"].color == "#cc4433"
    assert scene.materials["door"].color == "#663311"
    assert scene.materials["lighting"].color == "#fff2aa"
    assert scene.materials["overhead_tank"].color == "#227744"
    assert scene.materials["electrical"].color == "#cc2222"

    # Disabled services add nothing.
    plain = build_plan(small_brief())
    assert "mep" not in [s.id for s in plain.stages]
    assert not (expected <= {e.kind for e in plain.elements})


def test_service_validation_and_api_catalog(tmp_path, monkeypatch):
    bad = small_brief(
        services={
            "door": ServiceSpec(enabled=True, type="spaceship", unit="litres"),
        }
    )
    codes = {issue.code for issue in check_plan(build_plan(bad))}
    assert "service_type" in codes and "service_unit" in codes

    with pytest.raises(ValidationError):
        ServiceSpec(color="red")

    catalog = build3d_routes.catalog()
    assert len(catalog["services"]) == 13
    assert {"door", "electrical", "plumbing", "drain", "gas_pipeline", "overhead_tank"} <= {
        item["key"] for item in catalog["services"]
    }
    assert all(item["types"] and item["unit_options"] for item in catalog["services"])
    assert catalog["colors"] and catalog["swatches"]
    assert len(catalog["facings"]) == 8
    assert {item["id"] for item in catalog["sun_times"]} == {"morning", "noon", "afternoon", "evening"}
    assert catalog["defaults"]["plot_shape"] == "rectangle"
    assert catalog["defaults"]["unit_system"] == "metric"

    store = BuildStore(tmp_path / "build3d")
    monkeypatch.setattr(build3d_routes, "get_store", lambda: store)
    payload = small_brief(
        plot_shape="custom",
        plot_vertices_m=L_SHAPE,
        unit_system="imperial",
        facing="SW",
        sun_time="afternoon",
        colors={"brick": "#aa5533"},
        services={"door": ServiceSpec(enabled=True, type="glass_sliding", color="#335577")},
    ).model_dump()
    created = build3d_routes.create_plan(build3d_routes.PlanRequest(**payload))
    assert created["summary"]["plot_shape"] == "custom"
    assert created["summary"]["sun"]["facing"] == "SW"
    assert created["summary"]["services"]["door"]["color"] == "#335577"
    assert created["summary"]["unit_system"] == "imperial"
