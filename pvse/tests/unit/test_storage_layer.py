"""Unit tests for storage models, the in-memory store and repositories."""

from datetime import datetime, timedelta
from uuid import uuid4

import pytest

from pvse.storage import db, models
from pvse.storage.repositories import (
    ApprovalRepository,
    ApprovalRequestRepository,
    AssetFileRepository,
    AssetModelRepository,
    AssetRepository,
    AssetVersionRepository,
    ProjectEventRepository,
    ProjectRepository,
    RenderJobRepository,
    SceneRepository,
    SceneVisualPlanRepository,
    SequenceRepository,
    ShotRepository,
    StoryboardPlanRepository,
    VisualBibleRepository,
)


def test_models_to_dict_roundtrip():
    for obj in (
        models.Project(name="P"),
        models.Sequence(project_id="p"),
        models.Scene(sequence_id="s"),
        models.Shot(scene_id="sc"),
        models.Asset(project_id="p", name="hero"),
        models.AssetVersion(asset_id="a", version="v1"),
        models.RenderJob(project_id="p"),
        models.Approval(project_id="p"),
    ):
        d = obj.to_dict()
        assert isinstance(d, dict)
        assert len(d) >= 5

    assert models.Project().to_dict()["default_frame_rate"] == 30
    assert models.Scene(title="T").to_dict()["title"] == "T"
    assert models.Shot(shot_index=3).to_dict()["shot_index"] == 3
    assert models.Asset(name="hero").to_dict()["name"] == "hero"
    assert models.AssetVersion(version="v2").to_dict()["version"] == "v2"
    assert models.RenderJob(frames_completed=4).to_dict()["frames_completed"] == 4
    assert models.Approval(decision="approved").to_dict()["decision"] == "approved"
    assert models.generate_uuid() != models.generate_uuid()


def test_simple_models_construct():
    bible = models.VisualBibleModel(project_id="p")
    plan = models.SceneVisualPlanModel(project_id="p")
    request = models.ApprovalRequestModel(project_id="p")
    asset = models.AssetModel(project_id="p")
    storyboard = models.StoryboardPlanModel(project_id="p")
    assert bible.change_log == []
    assert plan.approval_status == "pending"
    assert request.status == "pending"
    assert asset.current_version == "v1.0.0"
    assert storyboard.version == "v1.0.0"


def test_in_memory_store_crud_and_sessions():
    store = db.InMemoryStore()
    rec = store.create("things", {"name": "a"})
    assert rec["id"]
    assert store.get("things", rec["id"]) is rec
    assert store.get("things", "nope") is None

    store.create("things", {"id": "fixed", "name": "b"})
    assert len(store.list("things")) == 2
    assert [r["name"] for r in store.list("things", {"name": "a"})] == ["a"]
    assert [r["name"] for r in store.query("things", name="b")] == ["b"]
    assert store.list("things", {"name": "zzz"}) == []

    updated = store.update("things", rec["id"], {"name": "c"})
    assert updated["name"] == "c"
    assert store.update("things", "missing", {"x": 1}) is None
    assert store.delete("things", rec["id"]) is True
    assert store.delete("things", rec["id"]) is False


@pytest.mark.asyncio
async def test_db_helpers():
    async with db.get_session() as session:
        assert session is db._store
    await db.init_db()
    await db.close_db()
    assert db.generate_uuid() != db.generate_uuid()


@pytest.mark.asyncio
async def test_project_repository():
    repo = ProjectRepository()
    pid = uuid4()
    created = await repo.create({"project_id": str(pid), "slug": "proj-a", "owner_id": "owner-1", "status": "active"})
    rid = created["id"]
    assert (await repo.get_by_id(rid))["slug"] == "proj-a"
    assert await repo.get_by_slug("proj-a") == created
    assert await repo.get_by_slug("missing") is None

    await repo.create({"slug": "proj-b", "owner_id": "owner-1", "status": "archived"})
    await repo.create({"slug": "proj-c", "owner_id": "other"})
    assert len(await repo.list_by_owner("owner-1")) == 2
    assert len(await repo.list_by_owner("owner-1", status="active")) == 1
    assert len(await repo.list_by_owner("owner-1", limit=1, offset=1)) == 1

    assert (await repo.update(rid, {"name": "Renamed"}))["name"] == "Renamed"
    assert await repo.archive(rid) is True
    assert (await repo.get_by_id(rid))["status"] == "archived"
    assert await repo.archive(uuid4()) is False
    assert await repo.delete(rid) is True
    assert await repo.get_by_id(rid) is None


@pytest.mark.asyncio
async def test_sequence_scene_shot_repositories():
    seq_repo = SequenceRepository()
    project = str(uuid4())
    s1 = await seq_repo.create({"project_id": project, "ordering": 2})
    s2 = await seq_repo.create({"project_id": project, "ordering": 1})
    assert await seq_repo.get_by_id(s2["id"]) == s2
    ordered = await seq_repo.list_by_project(project)
    assert [s["ordering"] for s in ordered] == [1, 2]
    assert len(await seq_repo.list_by_project(project, ordering=False)) == 2
    assert (await seq_repo.update(s1["id"], {"title": "Act 1"}))["title"] == "Act 1"
    assert await seq_repo.delete(s1["id"]) is True

    scene_repo = SceneRepository()
    sequence = str(uuid4())
    sc = await scene_repo.create({"sequence_id": sequence, "status": "draft"})
    sc2 = await scene_repo.create({"sequence_id": sequence, "status": "approved"})
    assert await scene_repo.get_by_id(sc["id"]) == sc
    assert len(await scene_repo.list_by_sequence(sequence)) == 2
    assert len(await scene_repo.list_by_sequence(sequence, status_filter="approved")) == 1

    updated = await scene_repo.update_vsdl(sc["id"], {"layer": []}, ["warn"])
    assert updated["vsdl_document"] == {"layer": []}
    assert updated["validation_errors"] == ["warn"]
    assert await scene_repo.update_vsdl(uuid4(), {}, []) is None
    assert (await scene_repo.update_status(sc["id"], "review"))["status"] == "review"
    approved = await scene_repo.approve(sc["id"], uuid4())
    assert approved["status"] == "approved" and approved["approved_by"]
    assert await scene_repo.approve(uuid4(), uuid4()) is None
    pending = await scene_repo.get_pending_approval()
    assert all(r["status"] == "draft" for r in pending)

    shot_repo = ShotRepository()
    scene = str(uuid4())
    shot = await shot_repo.create({"scene_id": scene, "shot_index": 1})
    await shot_repo.create({"scene_id": scene, "shot_index": 0})
    assert [s["shot_index"] for s in await shot_repo.list_by_scene(scene)] == [0, 1]
    assert len(await shot_repo.list_by_scene(scene, ordering=False)) == 2
    assert (await shot_repo.update(shot["id"], {"shot_index": 5}))["shot_index"] == 5
    assert await shot_repo.get_by_id(shot["id"]) is not None
    assert await shot_repo.delete(shot["id"]) is True


@pytest.mark.asyncio
async def test_asset_repositories():
    assets = AssetRepository()
    version_repo = AssetVersionRepository()
    project = str(uuid4())
    asset = await assets.create({"project_id": project, "type": "character", "name": "Hero"})
    await assets.create({"project_id": project, "type": "prop", "name": "Lamp"})
    assert await assets.get_by_id(asset["id"]) == asset
    assert len(await assets.list_by_project(project)) == 2
    assert len(await assets.list_by_project(project, type_filter="prop")) == 1
    assert len(await assets.list_by_project(project, limit=1)) == 1
    assert await assets.get_current_version(asset["id"]) is None
    assert await assets.get_current_version(uuid4()) is None

    version = await version_repo.create({"asset_id": asset["id"], "version": "v1", "status": "draft"})
    assert await version_repo.get_by_id(version["id"]) == version
    assert await version_repo.get_by_asset_and_version(asset["id"], "v1") == version
    with pytest.raises(KeyError):
        await version_repo.get_by_asset_and_version(asset["id"], "v9")
    assert len(await version_repo.list_by_asset(asset["id"])) == 1

    await assets.update_status(asset["id"], "active")
    asset["current_version_id"] = version["id"]
    assert await assets.get_current_version(asset["id"]) == version
    assert (await assets.update_status(asset["id"], "approved"))["status"] == "approved"
    await version_repo.approve(version["id"], uuid4())
    approved = await version_repo.get_approved_versions(asset["id"])
    assert len(approved) == 1 and approved[0]["status"] == "approved"
    await version_repo.deprecate(version["id"])
    assert (await version_repo.get_by_id(version["id"]))["status"] == "deprecated"

    file_repo = AssetFileRepository()
    f1 = await file_repo.create({"version_id": version["id"], "role": "image"})
    await file_repo.create({"version_id": version["id"], "role": "mesh"})
    assert len(await file_repo.list_by_version(version["id"])) == 2
    assert len(await file_repo.list_by_version(version["id"], role_filter="mesh")) == 1
    assert await file_repo.get_by_role(version["id"], "image") == f1
    assert await file_repo.get_by_role(version["id"], "missing") is None
    assert await file_repo.delete_by_version(version["id"]) == 2
    assert await file_repo.delete_by_version(version["id"]) == 0

    added = await assets.add_file(version["id"], "file://x", "image/png", 10, "abc", "poster")
    assert added["role"] == "poster"
    assert len(await assets.list_files_by_version(version["id"])) == 1
    assert len(await assets.list_files_by_version(version["id"], role_filter="image")) == 0
    assert await assets.get_file_by_role(version["id"], "poster") == added
    assert await assets.get_file_by_role(version["id"], "nope") is None
    assert await assets.get_dependency_closure(version["id"]) == []
    assert await assets.find_scenes_using_version(version["id"]) == []

    await version_repo.add_dependency(version["id"], "target-1")
    await version_repo.add_dependency(version["id"], "target-2", dependency_type="optional")
    assert await version_repo.get_dependencies(version["id"]) == {"target-1", "target-2"}
    assert await version_repo.has_cycle() is False
    assert await version_repo.get_transitive_closure() == {}


@pytest.mark.asyncio
async def test_render_job_repository():
    repo = RenderJobRepository()
    project = str(uuid4())
    scene = str(uuid4())
    job = await repo.create({"project_id": project, "scene_id": scene, "status": "queued", "input_hash": "h1"})
    await repo.create({"project_id": project, "scene_id": scene, "status": "completed", "input_hash": "h1"})
    assert await repo.get_by_id(job["id"]) == job
    assert len(await repo.list_by_project(project)) == 2
    assert len(await repo.list_by_project(project, status_filter="queued")) == 1
    assert len(await repo.list_by_scene(scene)) == 2
    assert (await repo.get_by_input_hash("h1"))["status"] == "completed"
    assert await repo.get_by_input_hash("missing") is None

    running = await repo.update_status(job["id"], "running")
    assert running["status"] == "running" and running["started_at"]
    first_started = running["started_at"]
    again = await repo.update_status(job["id"], "running")
    assert again["started_at"] == first_started
    failed = await repo.update_status(job["id"], "failed", error_message="boom", error_code="E1")
    assert failed["error_message"] == "boom" and failed["error_code"] == "E1" and failed["completed_at"]
    assert (await repo.increment_progress(job["id"], 12))["frames_completed"] == 12
    assert await repo.cancel(job["id"]) is False
    assert await repo.cancel(uuid4()) is False

    job2 = await repo.create({"project_id": project, "status": "running"})
    assert await repo.cancel(job2["id"]) is True
    assert (await repo.get_by_id(job2["id"]))["status"] == "cancelled"
    assert await repo.update_status(uuid4(), "running") is None


@pytest.mark.asyncio
async def test_approval_and_event_repositories():
    repo = ApprovalRepository()
    obj = str(uuid4())
    first = await repo.create({"object_type": "scene", "object_id": obj, "requested_at": "2026-01-01T00:00:00"})
    second = await repo.create({"object_type": "scene", "object_id": obj, "requested_at": "2026-02-01T00:00:00"})
    await repo.create({"object_type": "scene", "object_id": str(uuid4())})
    assert await repo.get_by_id(first["id"]) == first
    assert len(await repo.list_by_object("scene", obj)) == 2
    assert (await repo.get_latest_by_object("scene", obj))["id"] == second["id"]
    assert await repo.get_latest_by_object("scene", uuid4()) is None
    decided = await repo.decide(first["id"], "approved", uuid4(), comments="ok")
    assert decided["decision"] == "approved" and decided["comments"] == "ok"
    decided2 = await repo.decide(second["id"], "rejected", uuid4())
    assert "comments" not in decided2

    events = ProjectEventRepository()
    project = str(uuid4())
    await events.create({"project_id": project, "created_at": "2026-01-01T00:00:00"})
    await events.create({"project_id": project, "created_at": "2026-03-01T00:00:00"})
    await events.create({"project_id": str(uuid4())})
    listed = await events.list_by_project(project)
    assert len(listed) == 2
    assert [r["created_at"] for r in listed] == sorted((r["created_at"] for r in listed), reverse=True)
    assert len(await events.list_by_project(project, limit=1, offset=1)) == 1


@pytest.mark.asyncio
async def test_visual_bible_scene_plan_storyboard_approval_request_repos():
    bibles = VisualBibleRepository()
    project = str(uuid4())
    bible = await bibles.create({"project_id": project, "status": "draft"})
    assert await bibles.get_by_id(bible["id"]) == bible
    assert await bibles.get_by_project(project) == bible
    assert await bibles.get_by_project(uuid4()) is None
    assert (await bibles.update(bible["id"], {"name": "Bible"}))["name"] == "Bible"
    approved = await bibles.approve(bible["id"], uuid4())
    assert approved["status"] == "approved" and approved["approved_by"]
    logged = await bibles.add_change_log(bible["id"], {"field": "palette"})
    assert logged["change_log"][0]["field"] == "palette" and logged["change_log"][0]["timestamp"]
    assert await bibles.add_change_log(uuid4(), {"field": "x"}) is None

    plans = SceneVisualPlanRepository()
    scene_id = str(uuid4())
    plan = await plans.create({"project_id": project, "scene_id": scene_id, "approval_status": "pending"})
    await plans.create({"project_id": project, "scene_id": str(uuid4()), "approval_status": "approved"})
    assert await plans.get_by_id(plan["id"]) == plan
    assert await plans.get_by_scene(scene_id) == plan
    assert await plans.get_by_scene(uuid4()) is None
    assert len(await plans.list_by_project(project)) == 2
    assert len(await plans.list_by_project(project, status_filter="approved")) == 1
    assert (await plans.update_status(plan["id"], "approved"))["approval_status"] == "approved"
    assert (await plans.update(plan["id"], {"scene_number": 2}))["scene_number"] == 2

    boards = StoryboardPlanRepository()
    board = await boards.create({"project_id": project, "status": "draft"})
    assert await boards.get_by_id(board["id"]) == board
    assert await boards.get_by_project(project) == board
    assert await boards.get_by_project(uuid4()) is None
    assert (await boards.update(board["id"], {"status": "approved"}))["status"] == "approved"

    requests = ApprovalRequestRepository()
    past = (datetime.now() - timedelta(days=1)).isoformat()
    future = (datetime.now() + timedelta(days=1)).isoformat()
    overdue = await requests.create({"project_id": project, "status": "pending", "deadline": past})
    await requests.create({"project_id": project, "status": "pending", "deadline": future})
    await requests.create({"project_id": project, "status": "pending"})
    await requests.create({"project_id": project, "status": "approved", "deadline": past})
    assert await requests.get_by_id(overdue["id"]) == overdue
    assert len(await requests.list_by_project(project)) == 4
    assert len(await requests.list_by_project(project, status_filter="approved")) == 1
    assert len(await requests.list_pending_for_role(project, "director")) == 3
    assert [r["id"] for r in await requests.get_overdue(project)] == [overdue["id"]]
    assert len(await requests.get_overdue(str(uuid4()))) == 0
    decided = await requests.decide(overdue["id"], "approved", uuid4(), notes="go")
    assert decided["status"] == "approved" and decided["history"][0]["action"] == "decided"
    assert await requests.decide(uuid4(), "approved", uuid4()) is None


@pytest.mark.asyncio
async def test_asset_model_repository():
    repo = AssetModelRepository()
    project = str(uuid4())
    base = await repo.create({
        "asset_id": str(uuid4()), "project_id": project, "name": "hero_knight",
        "type": "character", "status": "draft",
    })
    await repo.create({"asset_id": str(uuid4()), "project_id": project, "name": "lamp", "type": "prop", "status": "approved"})
    assert await repo.get_by_id(base["id"]) == base
    assert await repo.get_by_name(project, "Hero Knight") == base
    assert await repo.get_by_name(project, "Hero Knight", type_filter="prop") is None
    assert await repo.get_by_name(project, "unknown") is None
    assert len(await repo.list_by_project(project)) == 2
    assert len(await repo.list_by_project(project, type_filter="prop")) == 1
    assert len(await repo.list_by_project(project, status_filter="draft")) == 1

    updated = await repo.update(base["id"], {"description": "brave"})
    assert updated["description"] == "brave"
    assert (await repo.update_status(base["id"], "approved"))["status"] == "approved"
    approved = await repo.approve(base["id"], uuid4(), notes="looks good")
    assert approved["approval_notes"] == "looks good" and approved["approved_at"]

    version = await repo.create_version(base["id"], "v2.0.0", {"description": "new", "unknown": 1})
    assert version["current_version"] == "v2.0.0"
    assert version["status"] == "draft"
    assert version["description"] == "new"
    assert version["asset_id"] != base["asset_id"]
    assert "unknown" not in version
    with pytest.raises(ValueError):
        await repo.create_version(uuid4(), "v2.0.0", {})

    approved_versions = await repo.get_approved_versions(project, "hero_knight")
    assert len(approved_versions) == 1
