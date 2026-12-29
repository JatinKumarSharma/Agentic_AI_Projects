"""Integration tests for health API endpoints."""


def test_health_endpoint(test_client):
    """Test that the health endpoint returns OK."""
    response = test_client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "pvse"


def test_version_endpoint(test_client):
    """Test that the version endpoint returns version info."""
    response = test_client.get("/api/v1/version")
    assert response.status_code == 200
    data = response.json()
    assert "api_version" in data
    assert "vsdl_version" in data


def test_api_docs_available(test_client):
    """Test that API docs are available."""
    response = test_client.get("/docs")
    assert response.status_code == 200


__all__ = [
    "test_health_endpoint",
    "test_version_endpoint",
    "test_api_docs_available",
]

# --- Coverage for the productions API routes ---

import asyncio as _asyncio
from pathlib import Path as _Path

import pytest as _pytest
from fastapi import HTTPException as _HTTPException

from pvse.api.routes import productions as _productions
from pvse.production.models import ProductionRequest as _ProductionRequest
from pvse.production.pipeline import ProductionPipeline as _ProductionPipeline
from pvse.production.store import ProductionStore as _ProductionStore


def _make_record(pid="prod1", **overrides):
    now = "2026-01-01T00:00:00+00:00"
    rec = {
        "id": pid, "title": "My Video", "idea": "x" * 200, "duration_seconds": 12,
        "aspect": "16:9", "style": "cinematic", "status": "running", "stage": "storyboard",
        "progress": 40, "error": None, "provider": "template", "script_json": {"title": "My Video"},
        "scenes_json": [
            {"index": 0, "title": "One", "on_screen_text": "One", "narration": "n", "duration_seconds": 6,
             "motif": "rings", "preview_ready": True},
            {"index": 1, "preview_ready": False},
        ],
        "vsdl_json": None, "video_rel": None, "created_at": now, "updated_at": now,
    }
    rec.update(overrides)
    return rec


def test_production_views_all_statuses():
    queued = _productions._detail(_make_record(status="queued", stage="script"))
    assert [s["status"] for s in queued["stages"]] == ["pending", "pending", "pending"]
    assert queued["output_url"] is None and queued["download_url"] is None

    active = _productions._detail(_make_record(status="running", stage="storyboard"))
    assert [s["status"] for s in active["stages"]] == ["done", "active", "pending"]
    assert active["scenes"][0]["preview_url"].endswith("/scenes/0/preview")
    assert active["scenes"][1]["preview_url"] is None
    assert active["scenes"][1]["motif"] == "rings"

    failed = _productions._detail(_make_record(status="failed", stage="render", error="boom"))
    assert [s["status"] for s in failed["stages"]] == ["done", "done", "failed"]
    failed_early = _productions._detail(_make_record(status="failed", stage="nonsense"))
    assert [s["status"] for s in failed_early["stages"]] == ["failed", "pending", "pending"]

    completed = _productions._detail(_make_record(status="completed", stage="done"))
    assert [s["status"] for s in completed["stages"]] == ["done", "done", "done"]
    assert completed["output_url"].endswith("/output")
    assert completed["download_url"].endswith("/download")

    empty = _productions._detail(_make_record(status="completed", scenes_json=None, title=None))
    assert empty["scenes"] == [] and empty["title"] == ""

    summary = _productions._summary(_make_record())
    assert summary["scene_count"] == 2 and summary["preview_count"] == 1
    assert summary["poster_url"].endswith("/scenes/0/preview")
    assert summary["output_url"] is None and len(summary["idea"]) == 180
    assert _productions._summary(_make_record(status="completed", scenes_json=[]))["poster_url"] is None


async def test_production_routes_direct(monkeypatch, tmp_path):
    store = _ProductionStore(tmp_path / "pvse.db")
    pipe = _ProductionPipeline(store, tmp_path)
    previous = _productions._pipeline
    _productions._pipeline = pipe
    try:
        assert _productions.data_dir() == _Path(__file__).resolve().parents[2] / "data"
        monkeypatch.setenv("PVSE_DATA_DIR", str(tmp_path / "custom"))
        assert _productions.data_dir() == tmp_path / "custom"
        monkeypatch.delenv("PVSE_DATA_DIR")

        rec = store.create(_make_record())
        assert _productions.get_pipeline() is pipe
        with _pytest.raises(_HTTPException) as exc:
            _productions._require_record("missing")
        assert exc.value.status_code == 404

        detail = await _productions.get_production(rec["id"])
        assert detail["id"] == rec["id"]
        listed = await _productions.list_productions(limit=10)
        assert listed["productions"][0]["id"] == rec["id"]

        with _pytest.raises(_HTTPException) as exc:
            await _productions.scene_preview(rec["id"], 0)
        assert exc.value.status_code == 404
        preview = pipe.preview_path(rec["id"], 0)
        preview.parent.mkdir(parents=True, exist_ok=True)
        preview.write_text("<svg/>", encoding="utf-8")
        response = await _productions.scene_preview(rec["id"], 0)
        assert response.media_type == "image/svg+xml"

        with _pytest.raises(_HTTPException) as exc:
            await _productions.production_output(rec["id"])
        assert exc.value.status_code == 409

        rel = f"outputs/{rec['id']}/video.mp4"
        video = tmp_path / rel
        video.parent.mkdir(parents=True, exist_ok=True)
        video.write_bytes(b"mp4")
        store.update(rec["id"], status="completed", video_rel=rel)
        output = await _productions.production_output(rec["id"])
        assert output.media_type == "video/mp4"
        download = await _productions.production_download(rec["id"])
        assert download.filename == "my-video.mp4"
        store.update(rec["id"], title="!!!")
        download2 = await _productions.production_download(rec["id"])
        assert download2.filename == "pvse-video.mp4"

        async def fake_submit(request, **kwargs):
            return store.create(_make_record("new1", idea=request.idea))

        monkeypatch.setattr(pipe, "submit", fake_submit)
        created = await _productions.create_production(_ProductionRequest(idea="hello", duration_seconds=8))
        assert created.status_code == 201
    finally:
        _productions._pipeline = previous
        store.close()


def test_production_routes_reset(monkeypatch, tmp_path):
    monkeypatch.setenv("PVSE_DATA_DIR", str(tmp_path / "data"))
    previous = _productions._pipeline
    _productions._pipeline = None
    try:
        pipe = _productions.get_pipeline()
        assert pipe.data_dir == tmp_path / "data"
        assert _productions.get_pipeline() is pipe
        _productions.reset_pipeline()
        assert _productions._pipeline is None
        _productions.reset_pipeline()
    finally:
        _productions.reset_pipeline()
        _productions._pipeline = previous
