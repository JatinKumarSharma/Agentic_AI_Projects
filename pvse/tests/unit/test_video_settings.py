"""Tests for the video resolution setting and its API."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from pvse import paths
from pvse.api.main import create_app
from pvse.production import video_settings


@pytest.fixture
def isolated_settings(monkeypatch, tmp_path):
    settings_file = tmp_path / "settings.json"
    monkeypatch.setenv("PVSE_SETTINGS_FILE", str(settings_file))
    monkeypatch.delenv("PVSE_API_KEY", raising=False)
    monkeypatch.setenv("PVSE_APP_ENV", "testing")
    return settings_file


@pytest.fixture
def client(isolated_settings):
    return TestClient(create_app(), base_url="http://127.0.0.1:8000")


def test_defaults_to_1080p_across_aspects(client):
    response = client.get("/api/v1/settings/video")
    assert response.status_code == 200
    body = response.json()
    assert body["preset"] == "1080p"
    assert (body["width"], body["height"]) == (1920, 1080)
    assert body["aspects"]["16:9"] == {"width": 1920, "height": 1080}
    assert body["aspects"]["9:16"] == {"width": 1080, "height": 1920}
    assert body["aspects"]["1:1"] == {"width": 1080, "height": 1080}
    assert [item["id"] for item in body["presets"]] == ["480p", "720p", "1080p", "1440p", "2160p"]


def test_put_preset_persists_to_settings_file(client, isolated_settings):
    response = client.put("/api/v1/settings/video", json={"preset": "720p"})
    assert response.status_code == 200
    body = response.json()
    assert body["preset"] == "720p"
    assert (body["width"], body["height"]) == (1280, 720)
    stored = json.loads(isolated_settings.read_text(encoding="utf-8"))
    assert stored["video"] == {"preset": "720p", "width": 1280, "height": 720}
    again = client.get("/api/v1/settings/video").json()
    assert again["preset"] == "720p"
    assert again["aspects"]["9:16"] == {"width": 720, "height": 1280}


def test_put_custom_resolution_and_aspects(client):
    response = client.put("/api/v1/settings/video", json={"preset": "custom", "width": 1600, "height": 900})
    assert response.status_code == 200
    body = response.json()
    assert (body["width"], body["height"]) == (1600, 900)
    assert body["aspects"]["16:9"] == {"width": 1600, "height": 900}
    assert body["aspects"]["9:16"] == {"width": 900, "height": 1600}
    assert body["aspects"]["1:1"] == {"width": 900, "height": 900}


def test_put_rejects_invalid_resolution(client):
    bad_preset = client.put("/api/v1/settings/video", json={"preset": "8k"})
    assert bad_preset.status_code == 400
    assert "Resolution preset" in bad_preset.json()["detail"]
    missing = client.put("/api/v1/settings/video", json={"preset": "custom"})
    assert missing.status_code == 400
    odd = client.put("/api/v1/settings/video", json={"preset": "custom", "width": 1001, "height": 900})
    assert odd.status_code == 400
    assert "even" in odd.json()["detail"]
    unknown = client.put("/api/v1/settings/video", json={"preset": "720p", "extra": True})
    assert unknown.status_code == 422
    too_small = client.put("/api/v1/settings/video", json={"preset": "custom", "width": 100, "height": 100})
    assert too_small.status_code == 422


def test_storage_path_survives_video_setting_write(client, isolated_settings):
    client.put("/api/v1/storage", json={"path": isolated_settings.parent.joinpath("data").as_posix()})
    client.put("/api/v1/settings/video", json={"preset": "480p"})
    stored = json.loads(isolated_settings.read_text(encoding="utf-8"))
    assert stored["storage"]["data_dir"].endswith("data")
    assert stored["video"]["preset"] == "480p"


def test_resolve_dimensions_uses_saved_setting_and_overrides(isolated_settings):
    video_settings.save_video_settings("1440p")
    assert video_settings.resolve_dimensions("16:9") == (2560, 1440)
    assert video_settings.resolve_dimensions("9:16") == (1440, 2560)
    assert video_settings.resolve_dimensions("1:1") == (1440, 1440)
    assert video_settings.resolve_dimensions("16:9", "720p") == (1280, 720)
    assert video_settings.resolve_dimensions("9:16", "720p") == (720, 1280)
    assert video_settings.resolve_dimensions("16:9", "custom", 1600, 900) == (1600, 900)


def test_resolve_dimensions_rejects_bad_override(isolated_settings):
    with pytest.raises(ValueError, match="Resolution preset"):
        video_settings.resolve_dimensions("16:9", "ultra")
    with pytest.raises(ValueError, match="width and height"):
        video_settings.resolve_dimensions("16:9", "custom")
    with pytest.raises(ValueError, match="even"):
        video_settings.resolve_dimensions("16:9", "custom", 1001, 900)


def test_corrupt_saved_setting_falls_back_to_1080p(isolated_settings):
    isolated_settings.write_text(json.dumps({"video": {"preset": "nonsense"}}), encoding="utf-8")
    active = video_settings.read_video_settings()
    assert active.preset == "1080p"
    assert (active.width, active.height) == (1920, 1080)
    assert paths.read_settings()["video"]["preset"] == "nonsense"


def test_vector_plan_uses_resolution_setting_and_overrides(isolated_settings):
    from pathlib import Path

    from pydantic import ValidationError

    from pvse.line.station import StationContext
    from pvse.production.vector_line import PlanStation, VectorBrief

    station = PlanStation()
    ctx = StationContext(data_dir=Path("/tmp/pvse-test-data"))
    brief = VectorBrief(idea="A lighthouse watches a storm.", duration_seconds=12, resolution="720p")
    plan = station.fallback(brief, ctx)
    assert (plan.width, plan.height) == (1280, 720)
    assert station.check(plan, brief, ctx) == []

    portrait = VectorBrief(
        idea="A lighthouse watches a storm.", duration_seconds=12, aspect="9:16", resolution="720p"
    )
    plan_portrait = station.fallback(portrait, ctx)
    assert (plan_portrait.width, plan_portrait.height) == (720, 1280)
    assert station.check(plan_portrait, portrait, ctx) == []

    custom = VectorBrief(
        idea="A lighthouse watches a storm.",
        duration_seconds=12,
        resolution="custom",
        width=1600,
        height=900,
    )
    plan_custom = station.fallback(custom, ctx)
    assert (plan_custom.width, plan_custom.height) == (1600, 900)
    assert station.check(plan_custom, custom, ctx) == []

    video_settings.save_video_settings("1440p")
    default = VectorBrief(idea="A lighthouse watches a storm.", duration_seconds=12)
    plan_default = station.fallback(default, ctx)
    assert (plan_default.width, plan_default.height) == (2560, 1440)

    with pytest.raises(ValidationError):
        VectorBrief(idea="A lighthouse watches a storm.", duration_seconds=12, resolution="ultra")
    with pytest.raises(ValidationError):
        VectorBrief(idea="A lighthouse watches a storm.", duration_seconds=12, resolution="custom")


def test_design_assets_and_vsdl_canvas_use_resolution(isolated_settings, tmp_path):
    from pvse.production import design, scriptwriter, vsdl
    from pvse.production.models import ProductionRequest, SceneSpec

    scene = SceneSpec(
        index=0,
        title="T",
        on_screen_text="Big headline here",
        narration="A narration line.",
        duration_seconds=4.0,
        motif="rings",
    )
    layout = design.design_scene_assets(scene, "16:9", "cinematic", 1, tmp_path / "scene", width=1280, height=720)
    assert layout["canvas"] == {"width": 1280, "height": 720}
    assert layout["layers"]["background"]["width"] == 1280

    request = ProductionRequest(idea="A lighthouse keeps watch over a stormy harbor.", duration_seconds=10)
    script = scriptwriter.template_script(request)
    layouts = {
        item.index: design.design_scene_assets(
            item,
            "16:9",
            "cinematic",
            len(script.scenes),
            tmp_path / f"scene_{item.index}",
            width=1280,
            height=720,
        )
        for item in script.scenes
    }
    document, assets = vsdl.build_vsdl("prod1", script, "16:9", layouts, width=1280, height=720)
    props = vsdl.compile_to_props(document, assets)
    assert (props["width"], props["height"]) == (1280, 720)


def test_production_request_validates_resolution(isolated_settings):
    from pydantic import ValidationError

    from pvse.production.models import ProductionRequest

    ok = ProductionRequest(idea="A lighthouse watches a storm.", duration_seconds=12, resolution="1080p")
    assert ok.resolution == "1080p"
    custom = ProductionRequest(
        idea="A lighthouse watches a storm.",
        duration_seconds=12,
        resolution="custom",
        width=1600,
        height=900,
    )
    assert (custom.width, custom.height) == (1600, 900)
    with pytest.raises(ValidationError):
        ProductionRequest(idea="A lighthouse watches a storm.", duration_seconds=12, resolution="bad")


def test_build3d_resolution_presets_and_custom(isolated_settings):
    from pydantic import ValidationError

    from pvse.build3d.models import RESOLUTIONS, BuildingBrief

    assert RESOLUTIONS["1080p"] == (1920, 1080)
    assert RESOLUTIONS["2160p"] == (3840, 2160)
    assert BuildingBrief(resolution="1440p").resolution == "1440p"
    custom = BuildingBrief(resolution="custom", width=1600, height=900)
    assert (custom.width, custom.height) == (1600, 900)
    with pytest.raises(ValidationError):
        BuildingBrief(resolution="custom", width=1001, height=900)
    with pytest.raises(ValidationError):
        BuildingBrief(resolution="custom")


def test_studio3d_profiles_cover_resolution_presets(isolated_settings):
    from pvse.studio3d.renderer import PROFILES

    for preset in ("480p", "720p", "1080p", "1440p", "2160p"):
        assert preset in PROFILES
    assert (PROFILES["1080p"].width, PROFILES["1080p"].height) == (1920, 1080)
