"""Integration: setup guide API and the Settings model/routing/GPU data over HTTP."""

from __future__ import annotations

from fastapi.testclient import TestClient

import pvse.config
from pvse.api.main import create_app
from pvse.production import model_guide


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


def test_model_guide_api_returns_specs_and_kaggle_steps(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    client = TestClient(create_app(), base_url="http://127.0.0.1:8000")
    response = client.get("/api/v1/model-guide")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body == model_guide.model_guide()
    assert body["guide_page"] == "/setup-guide.html"
    assert len(body["local_models"]) == 5
    assert body["api_minimum"]["gpu_required"] is False
    assert any(spec["kind"] == "sparse" for spec in body["local_models"])
    assert body["kaggle"]["weekly_gpu_hours"] == 30
    assert any("Create New Token" in step for step in body["kaggle"]["steps"])


def test_provider_setup_api_feeds_all_settings_tabs(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    client = TestClient(create_app(), base_url="http://127.0.0.1:8000")
    response = client.get("/api/v1/providers/setup")
    assert response.status_code == 200, response.text
    body = response.json()
    for key in ("catalog", "routing", "local", "questions", "presets", "connections"):
        assert key in body, key
    kinds = {question["kind"] for question in body["questions"]}
    assert "connect_key" in kinds
    assert "connect_router" in kinds
    assert "install_runtime" in kinds
    assert body["local"]["runtimes"]
    assert body["catalog"]["models"]
    assert body["routing"]
