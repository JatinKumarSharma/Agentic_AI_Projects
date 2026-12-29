"""Integration: vector style preset catalogue and style payload validation over HTTP."""

from __future__ import annotations

from fastapi.testclient import TestClient

import pvse.config
from pvse.api.main import create_app
from pvse.production import vector_styles


def _isolate(monkeypatch, tmp_path):
    for name in (
        "PVSE_API_KEY",
        "PVSE_PROVIDER_CONNECTION",
        "PVSE_PROVIDER_POOL",
        "PVSE_PROVIDER_MODELS",
        "PVSE_MODEL_ROUTES",
        "PVSE_PROVIDER_SETUP_DIR",
        "PVSE_STUDIO3D_ROOT",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("PVSE_APP_ENV", "testing")
    monkeypatch.setenv("PVSE_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("PVSE_SETTINGS_FILE", str(tmp_path / "settings.json"))
    pvse.config.reset_settings()


def test_vector_styles_api_lists_every_preset(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    client = TestClient(create_app(), base_url="http://127.0.0.1:8000")
    response = client.get("/api/v1/vector-styles")
    assert response.status_code == 200, response.text
    body = response.json()
    assert len(body["styles"]) == len(vector_styles.VECTOR_STYLE_IDS) == 26
    ids = [style["id"] for style in body["styles"]]
    assert ids == list(vector_styles.VECTOR_STYLE_IDS)
    for style in body["styles"]:
        assert style["label"]
        assert style["category"]
        assert style["description"]
        assert set(style["palette"]) == {"bg_top", "bg_bottom", "accent", "ink"}
        assert isinstance(style["effect_tags"], list)
        assert style["effects"]["look"]
    assert [kind["id"] for kind in body["scene_kinds"]] == list(vector_styles.SCENE_KIND_IDS)


def test_production_api_rejects_unknown_vector_style(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    client = TestClient(create_app(), base_url="http://127.0.0.1:8000")
    bad = client.post(
        "/api/v1/productions",
        json={"idea": "How tides work", "duration_seconds": 20, "styles": ["not-a-style"]},
    )
    assert bad.status_code == 422
    orphan_rule = client.post(
        "/api/v1/productions",
        json={
            "idea": "How tides work",
            "duration_seconds": 20,
            "style_rules": [{"style": "neon", "scene_kind": "opening"}],
        },
    )
    assert orphan_rule.status_code == 422


def test_run_api_rejects_unknown_vector_style(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    client = TestClient(create_app(), base_url="http://127.0.0.1:8000")
    bad = client.post(
        "/api/v1/runs",
        json={
            "line": "vector",
            "brief": {"idea": "How tides work", "duration_seconds": 20, "styles": ["not-a-style"]},
        },
    )
    assert bad.status_code == 400, bad.text
    body = bad.json()["detail"]
    assert any("style" in str(issue).lower() for issue in body)
