"""Unit tests for the Queue module (Celery tasks, Temporal workflows)."""

import pytest

from pvse.queue.tasks import celery_app, process_render
from pvse.queue.workflows import (
    RenderWorkflow,
    StoryRenderWorkflow,
    RenderJobInput,
    RenderJobResult,
    SceneRenderInput,
    StoryRenderInput,
    SceneRenderResult,
    StoryRenderResult,
    TEMPORAL_AVAILABLE,
)


def test_celery_app_configured():
    """Test that Celery app is configured with correct broker."""
    assert celery_app.conf.broker_url is not None
    assert "redis" in celery_app.conf.broker_url
    assert celery_app.conf.task_serializer == "json"


def test_render_job_input():
    """Test RenderJobInput dataclass."""
    input_data = RenderJobInput(
        job_id="test-123",
        scene_data={"duration_frames": 60},
        profile={"width": 1920, "height": 1080, "frame_rate": 30},
        renderer_id="remotion",
    )
    assert input_data.job_id == "test-123"
    assert input_data.renderer_id == "remotion"


def test_render_job_result():
    """Test RenderJobResult dataclass."""
    result = RenderJobResult(
        job_id="test-123",
        status="completed",
        output_uri="/renders/test-123.mp4",
        frames_rendered=60,
        duration_seconds=2.5,
    )
    assert result.status == "completed"
    assert result.frames_rendered == 60


def test_story_render_input():
    """Test StoryRenderInput with multiple scenes."""
    scenes = [
        SceneRenderInput(
            scene_number=1,
            scene_data={"duration_frames": 60},
            profile={"width": 1920, "height": 1080},
        ),
        SceneRenderInput(
            scene_number=2,
            scene_data={"duration_frames": 90},
            profile={"width": 1920, "height": 1080},
        ),
    ]
    story = StoryRenderInput(
        project_id="proj-1",
        story_title="Test Story",
        scenes=scenes,
        global_profile={"frame_rate": 30},
    )
    assert len(story.scenes) == 2
    assert story.scenes[0].scene_number == 1
    assert story.scenes[1].scene_number == 2


def test_story_render_result():
    """Test StoryRenderResult with scene results."""
    scenes = [
        SceneRenderResult(scene_number=1, status="completed", frames_rendered=60),
        SceneRenderResult(scene_number=2, status="completed", frames_rendered=90),
    ]
    result = StoryRenderResult(
        project_id="proj-1",
        story_title="Test",
        scenes=scenes,
        final_output_uri="/renders/final.mp4",
        total_duration_seconds=5.0,
    )
    assert result.total_duration_seconds == 5.0
    assert len(result.scenes) == 2


def test_temporal_available_flag():
    """Test TEMPORAL_AVAILABLE flag is boolean."""
    assert isinstance(TEMPORAL_AVAILABLE, bool)


@pytest.mark.asyncio
async def test_render_workflow_state():
    """Test RenderWorkflowState defaults."""
    from pvse.queue.workflows import RenderWorkflowState, TEMPORAL_AVAILABLE
    if TEMPORAL_AVAILABLE:
        state = RenderWorkflowState(job_id="")
        assert state.job_id == ""
        assert state.status == "pending"
        assert state.retry_count == 0
    else:
        # Stub class exists but has no attributes
        state = RenderWorkflowState()
        assert isinstance(state, RenderWorkflowState)


def test_celery_task_registration():
    """Test that Celery tasks are registered."""
    assert "pvse.queue.tasks.process_render" in celery_app.tasks
    assert "pvse.queue.tasks.cancel_render" in celery_app.tasks


__all__ = [
    "test_celery_app_configured",
    "test_render_job_input",
    "test_render_job_result",
    "test_story_render_input",
    "test_story_render_result",
    "test_temporal_available_flag",
    "test_render_workflow_state",
    "test_celery_task_registration",
]


# --- Coverage for the unified queue, in-process backend, stubs and broker ---

import asyncio
from datetime import datetime, timedelta

import pytest

from pvse.queue import broker, workflows
from pvse.queue.inprocess_backend import InProcessBackend, ScheduledJob
from pvse.queue.unified import (
    Job,
    JobPriority,
    JobRegistry,
    JobResult,
    JobStatus,
    QueueConfig,
    UnifiedQueue,
    enqueue_job,
    get_queue,
    job,
    set_queue,
    wait_for_job,
)


def test_job_roundtrip_and_enums():
    j = Job(
        name="render", payload={"a": 1}, priority=JobPriority.HIGH, tags=["x"], metadata={"m": 1},
        scheduled_at=datetime(2026, 1, 1),
    )
    d = j.to_dict()
    assert d["priority"] == JobPriority.HIGH.value
    assert d["scheduled_at"] == "2026-01-01T00:00:00"
    again = Job.from_dict(d)
    assert again.id == j.id and again.priority == JobPriority.HIGH
    assert again.scheduled_at == j.scheduled_at
    assert Job.from_dict({"name": "bare"}).priority == JobPriority.NORMAL
    assert JobPriority.HIGH.value > JobPriority.NORMAL.value
    assert JobStatus.COMPLETED.value == "completed"

    r = JobResult(job_id=j.id, status=JobStatus.COMPLETED, output={"ok": True}, metadata={"job_name": "render"})
    assert r.to_dict()["status"] == "completed"
    assert r.to_dict()["output"] == {"ok": True}


def test_queue_config_and_decorator_and_registry():
    cfg = QueueConfig()
    assert cfg.backend == "inprocess" and cfg.max_workers == 4 and cfg.default_timeout == 3600.0
    cfg2 = QueueConfig(backend="celery", max_workers=2, default_timeout=10.0)
    assert cfg2.backend == "celery" and cfg2.max_workers == 2 and cfg2.default_timeout == 10.0

    @job(name="decorated")
    async def handler(x):
        return x

    assert callable(handler)
    registry = JobRegistry()
    registry.register("handler", handler)
    assert registry.get("handler") is handler
    assert registry.get("missing") is None
    assert registry.list_jobs() == ["handler"]


def test_scheduled_job_ordering():
    a = ScheduledJob(priority=1, scheduled_at=datetime(2026, 1, 1), job=Job(name="a"), sequence=1)
    b = ScheduledJob(priority=2, scheduled_at=datetime(2026, 1, 1), job=Job(name="b"), sequence=1)
    c = ScheduledJob(priority=1, scheduled_at=datetime(2026, 1, 2), job=Job(name="c"), sequence=1)
    d = ScheduledJob(priority=1, scheduled_at=datetime(2026, 1, 1), job=Job(name="d"), sequence=2)
    assert a < b and a < c and a < d
    assert sorted([b, c, d, a]) == [a, d, c, b]


@pytest.mark.asyncio
async def test_unified_queue_inprocess_lifecycle():
    queue = UnifiedQueue(QueueConfig(max_workers=2))
    with pytest.raises(RuntimeError):
        _ = queue.backend

    await queue.initialize()
    await queue.initialize()
    assert queue.backend.name == "inprocess"

    jid = await queue.enqueue(Job(name="one", payload={"n": 1}))
    ids = await queue.enqueue_batch([Job(name="two"), Job(name="three")])
    assert len(ids) == 2
    assert await queue.health_check() is True
    assert (await queue.get_stats())["queued"] == 3

    result = JobResult(job_id=jid, status=JobStatus.COMPLETED, output={"done": True})
    assert await queue.backend.complete(jid, result) is True
    got = await queue.wait_for_result(jid, timeout=2)
    assert got.status == JobStatus.COMPLETED
    assert await queue.get_status(jid) == JobStatus.COMPLETED
    assert (await queue.get_result(jid)).job_id == jid
    assert await queue.cancel(jid) is True
    assert await queue.cancel(jid) is False
    assert await queue.requeue(jid) is True

    await queue.shutdown()
    assert queue._initialized is False
    await queue.shutdown()


@pytest.mark.asyncio
async def test_unified_queue_wait_timeout_and_globals():
    queue = UnifiedQueue(QueueConfig())
    with pytest.raises(asyncio.TimeoutError):
        await queue.wait_for_result("missing", timeout=0.05)

    previous = get_queue()
    set_queue(queue)
    try:
        jid = await enqueue_job(Job(name="global"))
        assert await queue.get_status(jid) == JobStatus.QUEUED
        assert await queue.cancel(jid) is True
        result = await wait_for_job(jid)
        assert result.status == JobStatus.CANCELLED
    finally:
        await queue.shutdown()
        set_queue(previous if isinstance(previous, UnifiedQueue) else None)


@pytest.mark.asyncio
async def test_inprocess_backend_dequeue_complete_and_stats():
    backend = InProcessBackend(QueueConfig(max_workers=5))
    await backend.initialize()
    try:
        j1 = await backend.enqueue(Job(name="low", priority=JobPriority.LOW))
        j2 = await backend.enqueue(Job(name="high", priority=JobPriority.HIGH))
        assert await backend.get_status(j1) == JobStatus.QUEUED

        jobs = await backend.dequeue("w1", max_jobs=5)
        assert {j.id for j in jobs} == {j1, j2}
        assert await backend.dequeue("w1") == []

        await backend.complete(j2, JobResult(job_id=j2, status=JobStatus.COMPLETED))
        stats = await backend.get_queue_stats()
        assert stats["completed"] == 1 and stats["workers"] == 1
        assert await backend.health_check() is True
    finally:
        await backend.shutdown()
    assert await backend.health_check() is False


@pytest.mark.asyncio
async def test_inprocess_backend_scheduling_cancel_requeue_fail():
    backend = InProcessBackend(QueueConfig(max_workers=2))
    await backend.initialize()
    try:
        future = datetime.utcnow() + timedelta(hours=1)
        sj = await backend.enqueue(Job(name="later", scheduled_at=future, retries=2, retry_delay=1.0))
        assert await backend.dequeue("w") == []
        assert await backend.get_status(sj) == JobStatus.QUEUED

        assert await backend.cancel(sj) is True
        assert await backend.get_status(sj) == JobStatus.CANCELLED
        assert await backend.cancel(sj) is False

        assert await backend.requeue(sj) is True
        assert await backend.requeue("unknown") is False

        assert await backend.fail(sj, "boom") is True
        assert await backend.get_result(sj) is None
        assert await backend.get_status(sj) == JobStatus.QUEUED

        assert await backend.fail(sj, "boom again", retry=False) is True
        result = await backend.get_result(sj)
        assert result.status == JobStatus.FAILED and result.error == "boom again"
        assert await backend.fail("missing", "x") is False
        assert await backend.get_status("missing") is None
        assert (await backend.get_queue_stats())["failed"] == 1
    finally:
        await backend.shutdown()


@pytest.mark.asyncio
async def test_inprocess_scheduler_releases_due_jobs():
    backend = InProcessBackend(QueueConfig(max_workers=1))
    await backend.initialize()
    try:
        due = await backend.enqueue(Job(name="due", scheduled_at=datetime.utcnow() - timedelta(seconds=1)))
        await asyncio.sleep(0.25)
        jobs = await backend.dequeue("w")
        assert [j.id for j in jobs] == [due]
    finally:
        await backend.shutdown()


@pytest.mark.asyncio
async def test_workflow_activity_stubs():
    if workflows.TEMPORAL_AVAILABLE:
        with pytest.raises(ValueError):
            await workflows.compile_scene_activity(workflows.RenderJobInput(job_id="j", scene_data={}, profile={}, renderer_id="nope"))
        with pytest.raises(ValueError):
            await workflows.render_scene_activity({"renderer_id": "nope"})
        with pytest.raises(ValueError):
            await workflows.concatenate_videos_activity({})
    else:
        with pytest.raises(NotImplementedError):
            await workflows.compile_scene_activity(workflows.RenderJobInput(job_id="j", scene_data={}, profile={}))
        with pytest.raises(NotImplementedError):
            await workflows.render_scene_activity({})
        with pytest.raises(NotImplementedError):
            await workflows.concatenate_videos_activity({})

    from pvse.queue import activities

    if not activities.TEMPORAL_AVAILABLE:
        with pytest.raises(NotImplementedError):
            await activities.compile_scene_activity({})
        with pytest.raises(NotImplementedError):
            await activities.render_scene_activity({})
        with pytest.raises(NotImplementedError):
            await activities.concatenate_videos_activity({})

    from pvse.queue.tasks import cancel_render

    assert cancel_render("job-1") == {"job_id": "job-1", "status": "cancelled"}


@pytest.mark.asyncio
async def test_broker_lifecycle(monkeypatch):
    closed = []

    class FakeRedis:
        async def close(self):
            closed.append(True)

    fake = FakeRedis()
    monkeypatch.setattr(broker.redis, "from_url", lambda url: fake)
    monkeypatch.setattr(broker, "_broker", None)
    assert await broker.get_broker() is fake
    assert await broker.get_broker() is fake
    await broker.close_broker()
    assert closed == [True]
    assert broker._broker is None
    await broker.close_broker()


# --- Temporal activities and workflows (real implementations when temporalio is installed) ---

from pvse.renderer.interface import RenderResult

_ACT_PROFILE = {
    "name": "preview", "width": 640, "height": 360, "frame_rate": 30,
    "quality_preset": "preview", "enable_effects": False, "enable_shadows": False,
}


class _ActAdapter:
    renderer_id = "fake"

    def __init__(self, status="completed"):
        self.status = status

    def compile(self, scene_data, resolver):
        return {"scene": scene_data, "asset": resolver("a1", "v1")}

    async def render_final(self, job_id, compiled, profile, output_dir):
        out = output_dir / f"{job_id}.mp4"
        out.write_bytes(b"vid")
        return RenderResult(
            job_id=job_id,
            status=self.status,
            output_uri=str(out) if self.status == "completed" else None,
            frames_rendered=5,
            duration_seconds=0.5,
            peak_memory_mb=1,
            errors=[] if self.status == "completed" else ["bad render"],
            warnings=[],
            metadata={},
        )


class _ActRegistry:
    def __init__(self, adapter=None):
        self.adapter = adapter or _ActAdapter()

    def get(self, renderer_id):
        return self.adapter if renderer_id == "fake" else None


@pytest.mark.skipif(not workflows.TEMPORAL_AVAILABLE, reason="temporalio not installed")
async def test_temporal_compile_and_render_activities(tmp_path, monkeypatch):
    from pvse.queue import activities

    registry = _ActRegistry()
    monkeypatch.setattr(activities, "create_default_registry", lambda: registry)

    compiled = await activities.compile_scene_activity(
        {"job_id": "j1", "scene_data": {"shots": []}, "renderer_id": "fake"})
    assert compiled == {"scene": {"shots": []}, "asset": "/assets/a1/v1"}
    with pytest.raises(ValueError):
        await activities.compile_scene_activity({"renderer_id": "missing"})

    monkeypatch.setenv("PVSE_RENDER_OUTPUT_DIR", str(tmp_path))
    res = await activities.render_scene_activity({
        "job_id": "j1", "compiled": compiled, "profile": _ACT_PROFILE, "renderer_id": "fake",
    })
    assert res["status"] == "completed" and res["frames_rendered"] == 5
    assert res["output_uri"] == str(tmp_path / "j1.mp4")
    assert (tmp_path / "j1.mp4").exists()

    registry.adapter = _ActAdapter(status="failed")
    failed = await activities.render_scene_activity({
        "job_id": "j2", "compiled": {}, "profile": _ACT_PROFILE, "renderer_id": "fake",
    })
    assert failed["status"] == "failed" and failed["errors"] == ["bad render"]

    with pytest.raises(ValueError):
        await activities.render_scene_activity({"job_id": "j", "renderer_id": "missing"})


@pytest.mark.skipif(not workflows.TEMPORAL_AVAILABLE, reason="temporalio not installed")
async def test_temporal_concatenate_activity(tmp_path, monkeypatch):
    from pvse.queue import activities

    monkeypatch.setenv("PVSE_RENDER_OUTPUT_DIR", str(tmp_path))

    with pytest.raises(ValueError):
        await activities.concatenate_videos_activity({"project_id": "p", "scene_uris": []})

    class _Proc:
        def __init__(self, rc):
            self.returncode = rc

        async def communicate(self):
            return b"", b""

    seen = {}

    async def _ok_exec(*cmd, **kw):
        seen["cmd"] = cmd
        return _Proc(0)

    monkeypatch.setattr(activities.asyncio, "create_subprocess_exec", _ok_exec)
    out = await activities.concatenate_videos_activity({"project_id": "p1", "scene_uris": ["/a.mp4", "/b.mp4"]})
    assert out["output_uri"] == str(tmp_path / "p1_final.mp4")
    assert "concat" in seen["cmd"]

    async def _bad_exec(*cmd, **kw):
        return _Proc(1)

    monkeypatch.setattr(activities.asyncio, "create_subprocess_exec", _bad_exec)
    with pytest.raises(RuntimeError, match="ffmpeg concat failed"):
        await activities.concatenate_videos_activity({"project_id": "p1", "scene_uris": ["/a.mp4"]})


@pytest.mark.skipif(not workflows.TEMPORAL_AVAILABLE, reason="temporalio not installed")
async def test_temporal_render_workflow(monkeypatch):
    calls = []

    async def _exec_activity(activity_fn, arg=None, **kw):
        calls.append(activity_fn.__name__)
        if activity_fn.__name__ == "compile_scene_activity":
            return {"compiled": True}
        return {"output_uri": "u://out.mp4", "frames_rendered": 7, "duration_seconds": 1.5}

    monkeypatch.setattr(workflows.workflow, "execute_activity", _exec_activity)

    wf = workflows.RenderWorkflow()
    result = await wf.run(workflows.RenderJobInput(job_id="j1", scene_data={}, profile=_ACT_PROFILE, renderer_id="fake"))
    assert result.status == "completed" and result.output_uri == "u://out.mp4"
    assert result.frames_rendered == 7 and result.duration_seconds == 1.5
    assert calls == ["compile_scene_activity", "render_scene_activity"]
    status = wf.get_status()
    assert status.status == "completed" and status.job_id == "j1"
    await wf.cancel()
    assert wf._cancelled is True

    async def _failing(activity_fn, arg=None, **kw):
        raise RuntimeError("boom")

    monkeypatch.setattr(workflows.workflow, "execute_activity", _failing)
    wf2 = workflows.RenderWorkflow()
    failed = await wf2.run(workflows.RenderJobInput(job_id="j2", scene_data={}, profile=_ACT_PROFILE))
    assert failed.status == "failed" and failed.error == "boom"
    assert wf2.get_status().status == "failed"


@pytest.mark.skipif(not workflows.TEMPORAL_AVAILABLE, reason="temporalio not installed")
async def test_temporal_story_render_workflow(monkeypatch):
    async def _child(run_fn, arg, **kw):
        if arg.job_id.endswith("_scene_2"):
            raise RuntimeError("scene two failed")
        return workflows.RenderJobResult(
            job_id=arg.job_id, status="completed", output_uri=f"u://{arg.job_id}.mp4",
            frames_rendered=3, duration_seconds=1.0,
        )

    async def _activity(activity_fn, arg=None, **kw):
        return {"output_uri": "u://final.mp4"}

    monkeypatch.setattr(workflows.workflow, "execute_child_workflow", _child)
    monkeypatch.setattr(workflows.workflow, "execute_activity", _activity)

    scenes = [
        workflows.SceneRenderInput(scene_number=n, scene_data={}, profile=_ACT_PROFILE)
        for n in (1, 2, 3)
    ]
    wf = workflows.StoryRenderWorkflow()
    result = await wf.run(workflows.StoryRenderInput(project_id="p1", story_title="T", scenes=scenes, global_profile=_ACT_PROFILE))
    assert result.project_id == "p1" and result.final_output_uri is None
    assert [s.status for s in result.scenes] == ["completed", "failed", "completed"]
    assert result.total_duration_seconds == 2.0
    progress = wf.get_progress()
    assert progress["total_scenes"] == 3 and progress["completed"] == 2

    # All-success path concatenates
    async def _child_ok(run_fn, arg, **kw):
        return workflows.RenderJobResult(job_id=arg.job_id, status="completed", output_uri="u://s.mp4",
                                         frames_rendered=1, duration_seconds=1.0)

    monkeypatch.setattr(workflows.workflow, "execute_child_workflow", _child_ok)
    wf2 = workflows.StoryRenderWorkflow()
    result2 = await wf2.run(workflows.StoryRenderInput(project_id="p2", story_title="T", scenes=scenes[:2], global_profile=_ACT_PROFILE))
    assert result2.final_output_uri == "u://final.mp4"
    assert [s.scene_number for s in result2.scenes] == [1, 2]

    # Cancelled workflow short-circuits scenes
    wf3 = workflows.StoryRenderWorkflow()
    await wf3.cancel()
    result3 = await wf3.run(workflows.StoryRenderInput(project_id="p3", story_title="T", scenes=scenes[:1], global_profile=_ACT_PROFILE))
    assert result3.scenes[0].status == "cancelled"
    assert wf3.get_progress()["progress_percent"] == 0
