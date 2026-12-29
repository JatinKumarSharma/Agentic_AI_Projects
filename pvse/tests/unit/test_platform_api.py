"""API tests for the platform routes wired to the service layer."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from pvse.api.main import create_app
from pvse.storage.db import _store


def _valid_vsdl() -> dict:
    path = Path("schemas/vsdl/test-corpus/valid/minimal_scene.json")
    return json.loads(path.read_text())


@pytest.fixture
def client(monkeypatch):
    import pvse.config as config

    monkeypatch.setenv("PVSE_APP_ENV", "testing")
    monkeypatch.delenv("PVSE_API_KEY", raising=False)
    config.reset_settings()
    _store._tables.clear()
    app = create_app()
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        _store._tables.clear()
        config.reset_settings()


def _create_project(client, slug="demo"):
    response = client.post("/api/v1/projects", json={"name": "Demo", "slug": slug})
    assert response.status_code == 201, response.text
    return response.json()


def _create_scene(client):
    project = _create_project(client, f"demo-{id(client)}")
    sequence = client.post(
        "/api/v1/sequences",
        json={"project_id": project["project_id"], "title": "Opening", "ordering": 1},
    )
    assert sequence.status_code == 201, sequence.text
    scene = client.post(
        "/api/v1/scenes",
        json={
            "sequence_id": sequence.json()["sequence_id"],
            "title": "Scene 1",
            "duration_frames": 90,
            "frame_rate": 30,
            "canvas_width": 1920,
            "canvas_height": 1080,
            "vsdl_document": _valid_vsdl(),
        },
    )
    assert scene.status_code == 201, scene.text
    return project, sequence.json(), scene.json()


def test_project_lifecycle(client):
    project = _create_project(client)
    assert project["project_id"] == project["project_id"]
    assert project["status"] == "active"
    assert project["owner_id"] == "00000000-0000-0000-0000-000000000000"

    duplicate = client.post("/api/v1/projects", json={"name": "Demo", "slug": "demo"})
    assert duplicate.status_code == 409

    fetched = client.get(f"/api/v1/projects/{project['project_id']}")
    assert fetched.status_code == 200
    assert fetched.json()["slug"] == "demo"

    listed = client.get("/api/v1/projects")
    assert listed.status_code == 200
    assert any(row["project_id"] == project["project_id"] for row in listed.json())

    updated = client.patch(
        f"/api/v1/projects/{project['project_id']}",
        json={"name": "Renamed", "owner_id": "ignored"},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Renamed"

    empty_update = client.patch(f"/api/v1/projects/{project['project_id']}", json={"owner_id": "x"})
    assert empty_update.status_code == 400

    archived = client.delete(f"/api/v1/projects/{project['project_id']}")
    assert archived.status_code == 204

    missing = "00000000-0000-0000-0000-0000000000ff"
    assert client.get(f"/api/v1/projects/{missing}").status_code == 404
    assert client.patch(f"/api/v1/projects/{missing}", json={"name": "x"}).status_code == 404
    assert client.delete(f"/api/v1/projects/{missing}").status_code == 404


def test_sequence_scene_and_shot_flow(client):
    _project, sequence, scene = _create_scene(client)
    assert scene["sequence_id"] == sequence["sequence_id"]
    assert scene["status"] == "draft"

    fetched_sequence = client.get(f"/api/v1/sequences/{sequence['sequence_id']}")
    assert fetched_sequence.status_code == 200
    assert fetched_sequence.json()["title"] == "Opening"

    fetched_scene = client.get(f"/api/v1/scenes/{scene['scene_id']}")
    assert fetched_scene.status_code == 200

    bad_scene = client.post(
        "/api/v1/scenes",
        json={
            "sequence_id": sequence["sequence_id"],
            "title": "Broken",
            "duration_frames": 30,
            "frame_rate": 30,
            "canvas_width": 1920,
            "canvas_height": 1080,
            "vsdl_document": {"schema_version": "1.0.0"},
        },
    )
    assert bad_scene.status_code == 400
    assert bad_scene.json()["detail"]["errors"]

    validated = client.post(
        f"/api/v1/scenes/{scene['scene_id']}/validate", json=_valid_vsdl()
    )
    assert validated.status_code == 200
    assert validated.json()["valid"] is True
    assert validated.json()["errors"] == []

    invalid_validation = client.post(
        f"/api/v1/scenes/{scene['scene_id']}/validate", json={"schema_version": "1.0.0"}
    )
    assert invalid_validation.status_code == 200
    assert invalid_validation.json()["valid"] is False
    assert invalid_validation.json()["errors"]

    shot = client.post(
        "/api/v1/shots",
        json={
            "scene_id": scene["scene_id"],
            "shot_index": 0,
            "start_frame": 0,
            "end_frame": 45,
            "camera_config": {"type": "orthographic"},
            "layer_refs": [{"layer_id": "layer_bg"}],
        },
    )
    assert shot.status_code == 201, shot.text
    assert shot.json()["shot_id"]

    bad_shot = client.post(
        "/api/v1/shots",
        json={
            "scene_id": scene["scene_id"],
            "shot_index": 1,
            "start_frame": 40,
            "end_frame": 10,
            "camera_config": {},
            "layer_refs": [],
        },
    )
    assert bad_shot.status_code == 400

    missing = "00000000-0000-0000-0000-0000000000ff"
    assert client.get(f"/api/v1/sequences/{missing}").status_code == 404
    assert client.get(f"/api/v1/scenes/{missing}").status_code == 404
    assert client.post("/api/v1/sequences", json={"project_id": missing, "title": "x"}).status_code == 404
    assert (
        client.post(
            "/api/v1/scenes",
            json={
                "sequence_id": missing,
                "title": "x",
                "duration_frames": 30,
                "frame_rate": 30,
                "canvas_width": 1920,
                "canvas_height": 1080,
                "vsdl_document": _valid_vsdl(),
            },
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/api/v1/shots",
            json={
                "scene_id": missing,
                "shot_index": 0,
                "start_frame": 0,
                "end_frame": 10,
                "camera_config": {},
                "layer_refs": [],
            },
        ).status_code
        == 404
    )


def test_asset_version_file_and_approval_flow(client):
    project = _create_project(client)
    created = client.post(
        "/api/v1/assets",
        json={"project_id": project["project_id"], "type": "svg", "name": "Logo"},
    )
    assert created.status_code == 201, created.text
    asset = created.json()
    assert asset["asset_id"]

    fetched = client.get(f"/api/v1/assets/{asset['asset_id']}")
    assert fetched.status_code == 200
    assert fetched.json()["name"] == "Logo"

    version = client.post(
        f"/api/v1/assets/{asset['asset_id']}/versions",
        json={"version": "v1.0.0", "metadata": {"author": "me"}, "files": []},
    )
    assert version.status_code == 201, version.text
    assert version.json()["status"] == "draft"

    duplicate = client.post(
        f"/api/v1/assets/{asset['asset_id']}/versions",
        json={"version": "v1.0.0", "metadata": {}, "files": []},
    )
    assert duplicate.status_code == 409

    bad_version = client.post(
        f"/api/v1/assets/{asset['asset_id']}/versions",
        json={"version": "1.0", "metadata": {}, "files": []},
    )
    assert bad_version.status_code == 400

    file_added = client.post(
        f"/api/v1/assets/{asset['asset_id']}/versions/v1.0.0/files",
        json={
            "storage_uri": "s3://bucket/logo.svg",
            "mime_type": "image/svg+xml",
            "size_bytes": 128,
            "checksum_sha256": "0" * 64,
            "role": "source",
        },
    )
    assert file_added.status_code == 201, file_added.text
    assert file_added.json()["version_id"] == version.json()["version_id"]

    approved = client.post(f"/api/v1/assets/{asset['asset_id']}/versions/v1.0.0/approve")
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "approved"
    assert approved.json()["approved_by"] == "00000000-0000-0000-0000-000000000000"

    again = client.post(f"/api/v1/assets/{asset['asset_id']}/versions/v1.0.0/approve")
    assert again.status_code == 409

    missing = "00000000-0000-0000-0000-0000000000ff"
    assert client.get(f"/api/v1/assets/{missing}").status_code == 404
    assert client.post("/api/v1/assets", json={"project_id": missing, "type": "svg", "name": "x"}).status_code == 404
    assert client.post(f"/api/v1/assets/{missing}/versions", json={"version": "v1.0.0"}).status_code == 404
    assert client.post(f"/api/v1/assets/{asset['asset_id']}/versions/v9.9.9/approve").status_code == 404
    assert (
        client.post(
            f"/api/v1/assets/{asset['asset_id']}/versions/v9.9.9/files",
            json={
                "storage_uri": "x",
                "mime_type": "text/plain",
                "size_bytes": 1,
                "checksum_sha256": "0" * 64,
                "role": "source",
            },
        ).status_code
        == 404
    )

    approval = client.post(
        "/api/v1/approvals",
        json={
            "project_id": project["project_id"],
            "object_type": "scene",
            "object_id": asset["asset_id"],
            "object_version": "v1.0.0",
            "requested_by": "00000000-0000-0000-0000-000000000000",
        },
    )
    assert approval.status_code == 201, approval.text
    assert approval.json()["decision"] == "pending"
    assert approval.json()["requested_at"]

    decided = client.post(
        f"/api/v1/approvals/{approval.json()['approval_id']}/decide",
        params={"decision": "approved", "decided_by": "00000000-0000-0000-0000-000000000000"},
    )
    assert decided.status_code == 200, decided.text
    assert decided.json()["decision"] == "approved"

    bad_decision = client.post(
        f"/api/v1/approvals/{approval.json()['approval_id']}/decide",
        params={"decision": "maybe", "decided_by": "00000000-0000-0000-0000-000000000000"},
    )
    assert bad_decision.status_code == 400

    missing_approval = client.post(
        f"/api/v1/approvals/{missing}/decide",
        params={"decision": "approved", "decided_by": "00000000-0000-0000-0000-000000000000"},
    )
    assert missing_approval.status_code == 404


def test_render_job_queue_cache_cancel(client):
    _project, _sequence, scene = _create_scene(client)
    queued = client.post(f"/api/v1/render-jobs/{scene['scene_id']}", json={})
    assert queued.status_code == 202, queued.text
    job = queued.json()
    assert job["status"] == "queued"
    assert job["cached"] is False

    in_flight = client.post(f"/api/v1/render-jobs/{scene['scene_id']}", json={})
    assert in_flight.status_code == 202, in_flight.text
    assert in_flight.json()["cached"] is False
    assert in_flight.json()["job_id"] != job["job_id"]

    status_response = client.get(f"/api/v1/render-jobs/{job['job_id']}")
    assert status_response.status_code == 200
    assert status_response.json()["status"] == "queued"

    import asyncio

    from pvse.storage.repositories.render_job_repository import RenderJobRepository

    repo = RenderJobRepository()
    job_uuid = __import__("uuid").UUID(job["job_id"])
    asyncio.run(repo.update_output_uri(job_uuid, "s3://bucket/out.mp4"))
    asyncio.run(repo.update_status(job_uuid, "completed"))

    cached = client.post(f"/api/v1/render-jobs/{scene['scene_id']}", json={})
    assert cached.status_code == 202, cached.text
    assert cached.json()["cached"] is True
    assert cached.json()["job_id"] == job["job_id"]
    assert cached.json()["status"] == "completed"

    cancel_again_queued = client.post(f"/api/v1/render-jobs/{in_flight.json()['job_id']}/cancel")
    assert cancel_again_queued.status_code == 200, cancel_again_queued.text
    assert cancel_again_queued.json()["status"] == "cancelled"

    cancelled = client.post(f"/api/v1/render-jobs/{job['job_id']}/cancel")
    assert cancelled.status_code == 409

    unknown = client.post(f"/api/v1/render-jobs/{scene['scene_id']}", json={"renderer_id": "nope"})
    assert unknown.status_code == 400

    missing = "00000000-0000-0000-0000-0000000000ff"
    assert client.post(f"/api/v1/render-jobs/{missing}", json={}).status_code == 404
    assert client.get(f"/api/v1/render-jobs/{missing}").status_code == 404
    assert client.post(f"/api/v1/render-jobs/{missing}/cancel").status_code == 404
