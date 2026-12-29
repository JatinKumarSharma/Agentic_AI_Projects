"""Integration: move the storage folder over HTTP and create a platform-guided run there."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

import pvse.config
from pvse import paths
from pvse.api.main import create_app
from pvse.build3d import service as build_service
from pvse.line import api as line_api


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


def test_storage_switch_persists_run_and_platform_advice(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    client = TestClient(create_app())
    try:
        platforms = client.get("/api/v1/platforms")
        assert platforms.status_code == 200
        assert any(row["id"] == "tiktok" for row in platforms.json()["platforms"])

        advice = client.post(
            "/api/v1/platforms/recommend",
            json={"platform": "tiktok", "line": "vector", "brief": {"aspect": "16:9", "duration_seconds": 90}},
        )
        assert advice.status_code == 200, advice.text
        assert advice.json()["recommended"] == {"aspect": "9:16", "duration_seconds": 90.0}

        target = tmp_path / "D-drive" / "PVSE"
        moved = client.put("/api/v1/storage", json={"path": str(target)})
        assert moved.status_code == 200, moved.text
        assert moved.json()["current"] == str(target)
        assert target.is_dir()
        saved = json.loads(paths.settings_file().read_text(encoding="utf-8"))
        assert saved["storage"]["data_dir"] == str(target)

        created = client.post(
            "/api/v1/runs",
            json={
                "line": "vector",
                "brief": {
                    "idea": "Why the sky is blue",
                    "duration_seconds": 90,
                    "aspect": "16:9",
                    "platform": "tiktok",
                    "accept_platform_advice": True,
                },
            },
        )
        assert created.status_code == 201, created.text
        run = created.json()
        assert run["brief"]["aspect"] == "9:16"
        assert run["brief"]["duration_seconds"] == 90.0
        assert run["answers"]["platform_advice"] == "accepted"
        assert run["answers"]["platform_guidance"]["platform"] == "TikTok"

        run_file = target / "runs" / run["id"] / "run.json"
        assert run_file.is_file()
        stored = json.loads(run_file.read_text(encoding="utf-8"))
        assert stored["answers"]["platform_guidance"]["hook"]
        fetched = client.get(f"/api/v1/runs/{run['id']}")
        assert fetched.status_code == 200
        assert fetched.json()["brief"]["aspect"] == "9:16"

        declined = client.post(
            "/api/v1/runs",
            json={
                "line": "vector",
                "brief": {
                    "idea": "Why the sky is blue at night",
                    "duration_seconds": 90,
                    "aspect": "16:9",
                    "platform": "tiktok",
                    "accept_platform_advice": False,
                },
            },
        )
        assert declined.status_code == 201, declined.text
        assert declined.json()["brief"]["aspect"] == "16:9"
        assert declined.json()["brief"]["duration_seconds"] == 90
        assert declined.json()["answers"] == {"platform": "tiktok", "platform_advice": "declined"}

        second = tmp_path / "E-drive" / "PVSE"
        copied = client.put("/api/v1/storage", json={"path": str(second), "copy_existing": True})
        assert copied.status_code == 200, copied.text
        assert copied.json()["copied"] >= 1
        assert (second / "runs" / run["id"] / "run.json").is_file()
        listed = client.get("/api/v1/runs")
        assert listed.status_code == 200
        assert run["id"] in [item["id"] for item in listed.json()["runs"]]
    finally:
        paths.set_storage(None)
        line_api.reset_engine()
        build_service.reset_store()
