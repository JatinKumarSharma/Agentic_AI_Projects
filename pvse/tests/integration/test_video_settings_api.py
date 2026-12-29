"""Integration: video resolution setting over HTTP, persisted to the settings file."""

from __future__ import annotations

import json

import pvse.config
from fastapi.testclient import TestClient
from pvse import paths
from pvse.api.main import create_app
from pvse.production import video_settings


def _isolate(monkeypatch, tmp_path):
    for name in (
        "PVSE_DATA_DIR",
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
    monkeypatch.setenv("PVSE_SETTINGS_FILE", str(tmp_path / "settings.json"))
    pvse.config.reset_settings()


def test_video_resolution_api_persists_preset_and_custom(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    client = TestClient(create_app(), base_url="http://127.0.0.1:8000")
    try:
        initial = client.get("/api/v1/settings/video")
        assert initial.status_code == 200
        assert initial.json()["preset"] == video_settings.DEFAULT_PRESET
        assert (initial.json()["width"], initial.json()["height"]) == (1920, 1080)

        saved = client.put("/api/v1/settings/video", json={"preset": "1080p"})
        assert saved.status_code == 200, saved.text
        assert saved.json()["preset"] == "1080p"
        assert (saved.json()["width"], saved.json()["height"]) == (1920, 1080)
        assert json.loads(paths.settings_file().read_text(encoding="utf-8"))["video"] == {
            "preset": "1080p",
            "width": 1920,
            "height": 1080,
        }

        custom = client.put(
            "/api/v1/settings/video", json={"preset": "custom", "width": 1600, "height": 900}
        )
        assert custom.status_code == 200, custom.text
        body = custom.json()
        assert body["preset"] == "custom"
        assert (body["width"], body["height"]) == (1600, 900)
        assert body["aspects"]["9:16"] == {"width": 900, "height": 1600}
        assert body["aspects"]["1:1"] == {"width": 900, "height": 900}
        assert json.loads(paths.settings_file().read_text(encoding="utf-8"))["video"] == {
            "preset": "custom",
            "width": 1600,
            "height": 900,
        }

        reloaded = client.get("/api/v1/settings/video")
        assert reloaded.json()["preset"] == "custom"
        assert (reloaded.json()["width"], reloaded.json()["height"]) == (1600, 900)
        assert video_settings.resolve_dimensions("9:16") == (900, 1600)

        bad = client.put(
            "/api/v1/settings/video", json={"preset": "custom", "width": 1281, "height": 720}
        )
        assert bad.status_code == 400
        assert "even numbers" in bad.json()["detail"]
        small = client.put(
            "/api/v1/settings/video", json={"preset": "custom", "width": 100, "height": 100}
        )
        assert small.status_code == 422
        unknown = client.put("/api/v1/settings/video", json={"preset": "8k"})
        assert unknown.status_code == 400
        assert json.loads(paths.settings_file().read_text(encoding="utf-8"))["video"]["preset"] == "custom"
    finally:
        pvse.config.reset_settings()
