"""Unit tests for configuration."""

from pvse.config import Settings, get_settings, reset_settings


def test_settings_defaults():
    """Test default settings values."""
    reset_settings()
    s = Settings()
    assert s.app_name == "pvse"
    assert s.api_port == 8000
    assert s.log_level == "INFO"
    assert s.renderer_default == "remotion"


def test_settings_from_env(monkeypatch):
    """Test settings override from environment variables."""
    monkeypatch.setenv("PVSE_APP_ENV", "testing")
    monkeypatch.setenv("PVSE_API_PORT", "9000")
    reset_settings()
    s = Settings()
    assert s.app_env == "testing"
    assert s.api_port == 9000


def test_get_settings_singleton():
    """Test that get_settings returns a singleton."""
    reset_settings()
    s1 = get_settings()
    s2 = get_settings()
    assert s1 is s2


__all__ = ["test_settings_defaults", "test_settings_from_env", "test_get_settings_singleton"]

# --- Coverage for the DI container and the plugin system ---

import asyncio

import pytest

from pvse.container import (
    Container,
    Lifecycle,
    RequestScope,
    create_container,
    get_container,
    inject,
    injectable,
    scoped,
    set_container,
    singleton,
    transient,
)
from pvse.plugins import (
    AIPlugin,
    ExporterPlugin,
    PipelineContext,
    PipelinePlugin,
    PluginBase,
    PluginCategory,
    PluginManager,
    PluginMetadata,
    PluginRegistry,
    RenderProfile,
    RenderResult,
    RendererPlugin,
    StylePlugin,
    ValidatorPlugin,
    get_plugin_manager,
    get_plugin_registry,
    plugin,
    set_plugin_manager,
    set_plugin_registry,
)


class _Engine:
    pass


class _Car:
    def __init__(self, engine: _Engine):
        self.engine = engine


@pytest.mark.asyncio
async def test_container_singleton_transient_scoped_and_factory():
    c = Container()
    c.register_singleton(_Engine)
    assert c.get_sync(_Engine) is c.get_sync(_Engine)
    assert (await c.get(_Engine)) is c.get_sync(_Engine)

    c.register_transient(_Car)
    assert c.get_sync(_Car) is not c.get_sync(_Car)
    assert isinstance(c.get_sync(_Car).engine, _Engine)

    c.register_factory(str, lambda: "made", lifecycle=Lifecycle.TRANSIENT)
    assert c.get_sync(str) == "made"

    class ScopedThing:
        pass

    c.register_scoped(ScopedThing)
    with RequestScope(c) as scope:
        assert scope.token is not None
        a = c.get_sync(ScopedThing)
        assert c.get_sync(ScopedThing) is a
    with RequestScope(c) as scope2:
        assert scope2.container is c
        assert isinstance(c.get_sync(ScopedThing), ScopedThing)

    instance = _Car(_Engine())
    c.register_instance(_Car, instance)
    assert c.get_sync(_Car) is instance


def test_container_autoregister_abstract_and_cycles():
    c = Container()

    class Impl:
        pass

    assert isinstance(c.get_sync(Impl), Impl)

    from abc import ABC, abstractmethod

    class AbstractThing(ABC):
        @abstractmethod
        def go(self): ...

    with pytest.raises(KeyError):
        c.get_sync(AbstractThing)

    def cycle_factory(car: _Car) -> _Car:
        return car

    c.register(_Car, factory=cycle_factory)
    with pytest.raises(RuntimeError):
        c.get_sync(_Car)
    c.clear()
    assert not c._registrations


@pytest.mark.asyncio
async def test_container_scan_decorators_and_inject():
    c = Container()

    @singleton
    class Single:
        pass

    @transient
    class Transient:
        pass

    @scoped
    class Scoped:
        pass

    @injectable(lifecycle=Lifecycle.SINGLETON)
    class Marked:
        pass

    import sys
    import types

    module = types.ModuleType("_pvse_test_mod_scan")
    module.Single = Single
    module.Transient = Transient
    module.Scoped = Scoped
    module.Marked = Marked
    module.Plain = _Engine
    sys.modules["_pvse_test_mod_scan"] = module
    try:
        c.scan("_pvse_test_mod_scan")
    finally:
        sys.modules.pop("_pvse_test_mod_scan", None)
    assert Single._pvse_lifecycle == Lifecycle.SINGLETON
    assert Transient._pvse_lifecycle == Lifecycle.TRANSIENT
    assert Scoped._pvse_lifecycle == Lifecycle.SCOPED

    previous = get_container()
    set_container(c)
    try:
        assert get_container() is c

        @inject
        def sync_fn(engine: _Engine, missing=None):
            return engine, missing

        engine, missing = sync_fn()
        assert isinstance(engine, _Engine)
        assert missing is None
        assert sync_fn(engine, 5) == (engine, 5)

        @inject
        async def async_fn(engine: _Engine, extra="x"):
            return engine, extra

        engine2, extra = await async_fn()
        assert isinstance(engine2, _Engine)
        assert extra == "x"
    finally:
        set_container(previous)
    assert isinstance(create_container(), Container)


def _meta(name="p", category=PluginCategory.RENDERER, **kw):
    return PluginMetadata(name=name, version="1.0.0", category=category, **kw)


class GoodPlugin(PluginBase):
    metadata = _meta("good")

    def __init__(self, config=None):
        super().__init__(config)
        self.started = False
        self.stopped = False

    async def initialize(self):
        self.started = True
        self._initialized = True

    async def shutdown(self):
        self.stopped = True
        self._initialized = False


class FailingShutdown(GoodPlugin):
    metadata = _meta("bad")

    async def shutdown(self):
        raise RuntimeError("nope")


class InvalidConfig(GoodPlugin):
    metadata = _meta("invalid")

    def validate_config(self):
        return ["bad config"]


@plugin(
    "styled", version="2.0.0", category=PluginCategory.STYLE, description="d",
    capabilities=["c"], supported_profiles=["p"], tags=["t"],
)
class StyledPlugin(GoodPlugin):
    pass


@plugin("depends", category=PluginCategory.EXPORTER, dependencies=["base"])
class DependentPlugin(GoodPlugin):
    metadata = _meta("depends", category=PluginCategory.EXPORTER, dependencies=["base"])


def _registry():
    return PluginRegistry(container=Container())


def test_plugin_decorator_sets_metadata():
    assert StyledPlugin.metadata.name == "styled"
    assert StyledPlugin.metadata.version == "2.0.0"
    assert StyledPlugin.metadata.category == PluginCategory.STYLE
    assert StyledPlugin.metadata.capabilities == ["c"]
    assert StyledPlugin._pvse_plugin is True


def test_plugin_registry_register_validate_and_select():
    reg = _registry()
    p = GoodPlugin(config={"a": 1})
    assert reg.register(p) is reg
    assert reg.get("good") is p
    assert reg.get_metadata("good") is p.metadata
    assert p.get_metadata() is p.metadata
    assert p.get_config() == {"a": 1}
    assert p.validate_config() == []
    assert reg.get("missing") is None and reg.get_metadata("missing") is None

    with pytest.raises(ValueError):
        reg.register(GoodPlugin())

    assert reg.get_by_category(PluginCategory.RENDERER) == [p]
    assert reg.get_by_category_metadata(PluginCategory.RENDERER) == [p.metadata]
    assert reg.get_by_category(PluginCategory.AI) == []
    assert reg.auto_select(PluginCategory.VALIDATOR) is None
    assert reg.auto_select(PluginCategory.RENDERER) is p

    low = GoodPlugin()
    low.metadata = _meta("low", auto_select_priority=1, supported_profiles=["mobile"])
    high = GoodPlugin()
    high.metadata = _meta("high", auto_select_priority=5, supported_profiles=["mobile", "desktop"])
    reg.register(low)
    reg.register(high)
    assert reg.auto_select(PluginCategory.RENDERER, "mobile") is high

    only_low = _registry()
    only_low.register(low)
    assert only_low.auto_select(PluginCategory.RENDERER, "desktop") is low

    listing = reg.list_plugins()
    assert any(item["name"] == "high" and item["priority"] == 5 for item in listing)


def test_plugin_dependency_validation():
    reg = _registry()
    with pytest.raises(ValueError):
        reg.register(DependentPlugin())

    base = GoodPlugin()
    base.metadata = _meta("base")
    reg.register(base)
    dep = DependentPlugin()
    reg.register(dep)
    assert reg.get("depends") is dep

    conflicting = GoodPlugin()
    conflicting.metadata = _meta("conflicting", conflicts=["base"])
    with pytest.raises(ValueError):
        reg.register(conflicting)


@pytest.mark.asyncio
async def test_plugin_registry_discover_and_shutdown(tmp_path, monkeypatch):
    import importlib.metadata as md

    monkeypatch.setattr(md, "entry_points", lambda group=None: [])
    reg = _registry()
    reg.add_plugin_path(tmp_path / "missing")
    reg.add_entry_point_group("pvse.test.nonexistent")
    assert await reg._load_from_path(tmp_path / "nope") == 0

    plugin_dir = tmp_path / "myplugins"
    plugin_dir.mkdir()
    (plugin_dir / "__init__.py").write_text("", encoding="utf-8")
    (plugin_dir / "_ignored.py").write_text("raise RuntimeError('should be skipped')\n", encoding="utf-8")
    (plugin_dir / "good_mod.py").write_text(
        "from pvse.plugins import PluginBase, PluginMetadata, PluginCategory\n"
        "class FoundPlugin(PluginBase):\n"
        "    metadata = PluginMetadata(name='found', version='1.0.0', category=PluginCategory.AI)\n"
        "    async def initialize(self):\n"
        "        self._initialized = True\n"
        "    async def shutdown(self):\n"
        "        self._initialized = False\n",
        encoding="utf-8",
    )
    (plugin_dir / "broken_mod.py").write_text("raise RuntimeError('broken import')\n", encoding="utf-8")
    reg.add_plugin_path(plugin_dir)
    count = await reg.discover()
    assert count == 1
    assert reg.get("found") is not None
    assert reg.get("found")._initialized is True

    manager = PluginManager(reg)
    assert manager.get_plugin("found") is reg.get("found")
    assert manager.list_plugins()
    await manager.shutdown()
    assert reg.get("found") is None
    assert reg.list_plugins() == []


@pytest.mark.asyncio
async def test_plugin_manager_startup_reload_and_errors(tmp_path):
    reg = _registry()
    reg.register(GoodPlugin())
    manager = PluginManager(reg)
    assert await manager.reload_plugin("good") is False
    assert await manager.reload_plugin("missing") is False

    reg2 = _registry()
    reg2._entry_point_groups = []
    m2 = PluginManager(reg2)
    assert await m2.startup([tmp_path / "empty"]) == 0

    reg3 = _registry()
    reg3._entry_point_groups = []
    reg3.register(FailingShutdown())
    await PluginManager(reg3).shutdown()

    bad = _registry()
    bad._entry_point_groups = []
    bad.register(InvalidConfig())
    with pytest.raises(ValueError):
        await bad.discover()


@pytest.mark.asyncio
async def test_initialize_all_orders_dependencies():
    reg = _registry()
    b = GoodPlugin()
    b.metadata = _meta("base", category=PluginCategory.AI)
    reg.register(b)
    reg.register(DependentPlugin())
    await reg._initialize_all()
    assert b.started is True


@pytest.mark.asyncio
async def test_plugin_entry_points_and_globals(monkeypatch):
    reg = _registry()

    class FakeEP:
        name = "ep1"

        def load(self):
            return GoodPlugin

    class FakeEPBad:
        name = "ep2"

        def load(self):
            raise RuntimeError("bad ep")

    class FakeEPNotPlugin:
        name = "ep3"

        def load(self):
            return str

    import importlib.metadata as md

    def fake_entry_points(group=None):
        if group == "pvse.renderers":
            return [FakeEP(), FakeEPBad(), FakeEPNotPlugin()]
        raise KeyError("missing group")

    monkeypatch.setattr(md, "entry_points", fake_entry_points)
    reg._entry_point_groups = ["pvse.renderers", "pvse.styles"]
    count = await reg._load_from_entry_points()
    assert count == 1

    previous_reg = get_plugin_registry()
    previous_mgr = get_plugin_manager()
    try:
        set_plugin_registry(reg)
        assert get_plugin_registry() is reg
        mgr = PluginManager(reg)
        set_plugin_manager(mgr)
        assert get_plugin_manager() is mgr
    finally:
        set_plugin_registry(previous_reg)
        set_plugin_manager(previous_mgr)


def test_plugin_dataclasses_and_abstract_bases():
    ctx = PipelineContext(project_id="p", job_id="j")
    assert ctx.variables == {} and ctx.artifacts == {}
    profile = RenderProfile(
        name="n", width=1920, height=1080, frame_rate=30, quality_preset="high",
        enable_effects=True, enable_shadows=True,
    )
    assert profile.sample_rate == 48000
    result = RenderResult(
        job_id="j", status="completed", output_uri=None, frames_rendered=1,
        duration_seconds=1.0, peak_memory_mb=1, errors=[], warnings=[], metadata={},
    )
    assert result.status == "completed"

    for base in (RendererPlugin, StylePlugin, ExporterPlugin, PipelinePlugin, ValidatorPlugin, AIPlugin):
        assert issubclass(base, PluginBase)
        with pytest.raises(TypeError):
            base()



# --- Coverage for remaining small modules ---

import asyncio as _asyncio
import uuid as _uuid
from types import SimpleNamespace
from datetime import datetime as _datetime
from uuid import UUID as _UUID

import pvse.domain.models as _domain_models
from pvse.core.events import EventEmitter as _EventEmitter
from pvse.core.locks import DistributedLock as _DistributedLock, scene_render_lock as _scene_render_lock
from pvse.core.sandbox_service import SandboxService as _SandboxService
from pvse.domain.registry.asset_registry import AssetRegistry as _AssetRegistry
from pvse.domain.registry.dependency_graph import DependencyGraph as _DependencyGraph
from pvse.domain.registry.version_controller import VersionBump as _VersionBump, VersionController as _VersionController
from pvse.queue.unified import (
    BaseWorker as _BaseWorker,
    Job as _Job,
    JobContext as _JobContext,
    JobResult as _JobResult,
    JobStatus as _JobStatus,
    QueueConfig as _QueueConfig,
    UnifiedQueue as _UnifiedQueue,
    get_job_registry as _get_job_registry,
    get_queue as _get_queue,
    set_queue as _set_queue,
    register_job as _register_job,
    run_job as _run_job,
)
from pvse.sandbox.container import ContainerRuntime as _ContainerRuntime, MockContainerRuntime as _MockContainerRuntime
from pvse.sandbox.limits import SandboxLimits as _SandboxLimits, limits_from_settings as _limits_from_settings
from pvse.sandbox.security import SecurityContext as _SecurityContext, default_security_context as _default_security_context
from pvse.sandbox.worker_pool import WorkerPool as _WorkerPool


def test_domain_models_validation():
    ref = _domain_models.AssetRef(asset_id=_uuid.uuid4(), version="v1.0.0")
    assert ref.opacity == 1.0 and ref.z_index == 0
    assert ref.transform is None
    layer = _domain_models.Layer(layer_id="l1", asset_ref=ref)
    assert layer.visible is True
    cam = _domain_models.Camera(type="static", movement=_domain_models.CameraMovement(type="pan", keyframes=[]))
    assert cam.field_of_view == 60.0
    shot = _domain_models.Shot(
        shot_id=_uuid.uuid4(), start_frame=0, end_frame=10, camera=cam,
        layers=[_domain_models.LayerInstance(layer_id="l1", asset_ref=ref)],
    )
    assert shot.layers[0].animations == []
    with pytest.raises(Exception):
        _domain_models.Shot(shot_id=_uuid.uuid4(), start_frame=5, end_frame=5, camera=cam, layers=[_domain_models.LayerInstance(layer_id="l1", asset_ref=ref)])
    with pytest.raises(Exception):
        _domain_models.AssetRef(asset_id=_uuid.uuid4(), version="1.0")
    for cls in (
        _domain_models.NormalizedPoint, _domain_models.Transform2D, _domain_models.AnimationTrack,
        _domain_models.AudioCue, _domain_models.Constraint, _domain_models.Canvas,
        _domain_models.Environment, _domain_models.VsdlScene,
    ):
        assert cls.__name__


@pytest.mark.asyncio
async def test_queue_worker_and_job_context():
    queue = _UnifiedQueue(_QueueConfig(max_workers=1))
    job = _Job(name="work", payload={"x": 2})
    jid = await queue.enqueue(job)
    job.id = jid

    async with _JobContext(job, queue) as ctx:
        assert ctx.job is job
    assert ctx.result.status == _JobStatus.COMPLETED
    assert await queue.get_result(jid) is not None

    job2 = _Job(name="bad", payload={})
    jid2 = await queue.enqueue(job2)
    job2.id = jid2
    with pytest.raises(RuntimeError):
        async with _JobContext(job2, queue):
            raise RuntimeError("oops")
    assert queue.backend is not None

    async def handler(payload):
        return payload["x"] * 2

    earlier = _get_queue()
    _set_queue(queue)
    try:
        result = await _run_job(job, handler)
        assert result.status == _JobStatus.COMPLETED and result.output == 4
    finally:
        await queue.shutdown()
        _set_queue(earlier if isinstance(earlier, _UnifiedQueue) else None)

    queue2 = _UnifiedQueue(_QueueConfig(max_workers=1))
    await queue2.initialize()
    try:
        worker = _BaseWorker(queue2, max_jobs=5)
        seen = []

        async def ok(payload):
            seen.append(payload)
            return "done"

        async def boom(payload):
            raise ValueError("bad job")

        worker.register_handler("ok", ok)
        worker.register_handler("boom", boom)
        j1 = await queue2.backend.enqueue(_Job(name="ok", payload=1))
        j2 = await queue2.backend.enqueue(_Job(name="boom", payload=2))
        j3 = await queue2.backend.enqueue(_Job(name="nohandler", payload=3))
        jobs = await queue2.backend.dequeue("w")
        for j in jobs:
            await worker._process_job(j)
        assert seen == [1]
        assert (await queue2.backend.get_result(j1)).output == "done"
        # failing jobs go back into the scheduled heap for retry
        retried = {jid for _, _, jid in queue2.backend._scheduled}
        assert j2 in retried and j3 in retried
        assert await queue2.backend.get_result(j2) is None
        assert await queue2.backend.fail(j2, "fatal", retry=False) is True
        assert (await queue2.backend.get_result(j2)).status == _JobStatus.FAILED

        task = _asyncio.create_task(worker.start())
        await _asyncio.sleep(0.05)
        task.cancel()
        try:
            await task
        except _asyncio.CancelledError:
            pass
    finally:
        await queue2.shutdown()

    registry = _get_job_registry()
    assert registry is _get_job_registry()

    @_register_job("named")
    async def named(payload):
        return payload

    assert registry.get("named") is named


@pytest.mark.asyncio
async def test_sandbox_modules():
    runtime = _MockContainerRuntime()
    assert isinstance(runtime, _ContainerRuntime)
    cid = await runtime.start_container("img", {}, {}, {})
    assert cid == "mock-container-id"
    assert await runtime.stop_container(cid) is True
    assert await runtime.get_logs(cid) == ""

    limits = _limits_from_settings(SimpleNamespace(sandbox_cpu_limit=1.5, sandbox_memory_limit="2g", sandbox_wall_time_preview=60))
    assert limits.memory_mb == 2000 and limits.cpu_cores == 1.5 and limits.wall_time_seconds == 60
    assert _SandboxLimits().max_pids == 100
    assert _default_security_context.no_network is True
    assert _SecurityContext(max_processes=5).max_processes == 5

    pool = _WorkerPool(max_workers=1)
    w = await pool.acquire()
    assert w == "worker_1" and await pool.acquire() is None
    pool._workers[w]["status"] = "busy"
    assert (await pool.get_stats()) == {"active": 1, "max": 1, "idle": 0}
    await pool.release(w)
    await pool.release("missing")


@pytest.mark.asyncio
async def test_sandbox_service_lifecycle():
    svc = _SandboxService()
    worker = await svc.acquire_worker()
    assert worker["id"] == "worker_1"
    stats = await svc.get_worker_pool_stats()
    assert stats["max_workers"] >= 1
    await svc.release_worker(worker["id"])
    await svc.release_worker("missing")
    result = await svc.execute_render(_uuid.uuid4(), {"duration_frames": 10}, {}, {})
    assert result["status"] == "completed" and result["frames_rendered"] == 10
    assert await svc.cancel_execution(_uuid.uuid4()) is True


@pytest.mark.asyncio
async def test_events_and_locks_with_fake_redis(monkeypatch):
    published = []

    class FakeRedis:
        def __init__(self):
            self.closed = False
            self.values = {}
            self.set_result = True

        async def close(self):
            self.closed = True

        async def publish(self, channel, data):
            published.append((channel, data))

        async def set(self, key, value, nx=None, ex=None):
            if self.set_result:
                self.values[key] = value
                return True
            return None

        async def eval(self, script, numkeys, key, token):
            self.values.pop(key, None)
            return 1

    fake = FakeRedis()
    from pvse.core import events as events_mod, locks as locks_mod

    monkeypatch.setattr(events_mod.redis, "from_url", lambda url: fake)
    emitter = _EventEmitter()
    await emitter.emit("chan", "type", {"a": 1})  # no-op without connection
    await emitter.start()
    await emitter.emit("chan", "type", {"a": 1}, actor_id=_uuid.uuid4())
    await emitter.stop()
    assert published and published[0][0] == "chan" and '"a": 1' in published[0][1]
    await emitter.stop()

    monkeypatch.setattr(locks_mod.redis, "from_url", lambda url: fake)
    lock = _DistributedLock("my_key", ttl_seconds=10)
    assert _scene_render_lock("s1")._lock_key == "lock:scene_render:s1"
    async with lock:
        assert "lock:my_key" in fake.values
    assert "lock:my_key" not in fake.values

    fake.set_result = False
    with pytest.raises(TimeoutError):
        async with _DistributedLock("other"):
            pass


class _SyncVersionRepo:
    def __init__(self):
        self.versions = {}

    async def add(self, version_id, asset_id, version, status="draft"):
        rec = {"version_id": version_id, "asset_id": asset_id, "version": version, "status": status,
               "metadata": {}, "created_at": _datetime.now(), "approved_by": None, "approved_at": None}
        self.versions[version_id] = rec
        return rec

    async def get_by_id(self, version_id):
        return self.versions.get(version_id)

    async def get_approved_versions(self, asset_id):
        return [v for v in self.versions.values() if v["asset_id"] == asset_id and v["status"] == "approved"]


async def test_version_controller_and_dependency_graph():
    repo = _SyncVersionRepo()
    vc = _VersionController(repo)
    assert vc.parse_version("v2.3.4") == (2, 3, 4)
    with pytest.raises(ValueError):
        vc.parse_version("2.3.4")
    assert vc.bump_version("v1.2.3", "patch") == "v1.2.4"
    assert vc.bump_version("v1.2.3", "minor") == "v1.3.0"
    assert vc.bump_version("v1.2.3", "major") == "v2.0.0"
    with pytest.raises(ValueError):
        vc.bump_version("v1.2.3", "huge")

    assert isinstance(vc.recommend_bump("v1.0.0", "breaking change"), _VersionBump)
    assert vc.recommend_bump("v1.0.0", "breaking change").bump_type == "major"
    assert vc.recommend_bump("v1.0.0", "add new pose").bump_type == "minor"
    assert vc.recommend_bump("v1.0.0", "tweak colours").bump_type == "patch"

    await repo.add("v1", "a1", "v1.0.0", status="approved")
    assert await vc.is_approved("v1") is True
    assert await vc.is_approved("missing") is False
    assert await vc.can_use_in_scene("v1") is True
    assert len(await vc.get_approved_versions("a1")) == 1

    class FakeDepRepo:
        def __init__(self):
            self.deps = []

        async def add_dependency(self, source_version_id, target_version_id, dependency_type="requires"):
            self.deps.append((source_version_id, target_version_id))

        async def get_dependencies(self, version_id):
            return {t for s, t in self.deps if s == version_id}

        async def has_cycle(self):
            return False

        async def get_transitive_closure(self):
            return {"b": {"c"}}

    dep_repo = FakeDepRepo()
    graph = _DependencyGraph(dep_repo)
    await graph.add_dependency("a", "b")
    assert dep_repo.deps == [("a", "b")]
    assert await graph.get_dependencies("a") == {"b"}
    assert await graph.get_dependents("b") == {"c"}
    assert await graph.get_dependents("a") == set()
    assert await graph.has_cycle() is False
    with pytest.raises(ValueError):
        await graph.add_dependency("x", "x")


class _SyncAssetRepo:
    def __init__(self):
        self.assets = {}
        self.files = []

    async def create(self, data):
        rec = dict(data)
        rec["id"] = data["asset_id"]
        self.assets[data["asset_id"]] = rec
        return rec

    async def add_file(self, **data):
        self.files.append(data)
        return data

    async def get_dependency_closure(self, version_id):
        return ["dep1"]

    async def find_scenes_using_version(self, version_id):
        return ["scene1"]


class _SyncAssetVersionRepo:
    def __init__(self):
        self.versions = {}

    async def create(self, data):
        rec = dict(data)
        rec["id"] = data["version_id"]
        self.versions[data["version_id"]] = rec
        return rec

    async def get_by_id(self, version_id):
        return self.versions[version_id]

    async def get_by_asset_and_version(self, asset_id, version):
        for v in self.versions.values():
            if v["asset_id"] == asset_id and v["version"] == version:
                return v
        raise KeyError(version)

    async def approve(self, version_id, approved_by):
        rec = self.versions[version_id]
        rec["status"] = "approved"
        rec["approved_by"] = approved_by
        rec["approved_at"] = _datetime.now()
        return rec


async def test_asset_registry_with_sync_repos():
    assets = _SyncAssetRepo()
    versions = _SyncAssetVersionRepo()
    registry = _AssetRegistry(assets, versions)
    info = await registry.create_asset("proj", "character", "Hero", "desc")
    assert info.asset_id in assets.assets and info.status == "active"

    files = [{"storage_uri": "s3://x", "mime_type": "image/png", "size_bytes": 1, "checksum_sha256": "abc", "role": "image"}]
    vinfo = await registry.create_version(info.asset_id, "v1.0.0", {"k": 1}, files)
    assert vinfo.status == "draft" and len(assets.files) == 1
    with pytest.raises(ValueError):
        await registry.create_version(info.asset_id, "1.0", {}, [])
    assert (await registry.get_asset_version(info.asset_id, "v1.0.0"))["version_id"] == vinfo.version_id

    approved = await registry.approve_version(vinfo.version_id, "user1")
    assert approved.status == "approved" and approved.approved_by == "user1"
    with pytest.raises(ValueError):
        await registry.approve_version(vinfo.version_id, "user1")
    assert await registry.get_dependency_closure(vinfo.version_id) == ["dep1"]
    assert await registry.invalidate_dependents(vinfo.version_id) == ["scene1"]


# --- Coverage for CLI command functions (typer stubbed when not installed) ---

import importlib as _importlib
import sys as _sys
import types as _types


def _install_typer_stub():
    if "typer" in _sys.modules:
        return
    stub = _types.ModuleType("typer")

    class _Exit(Exception):
        def __init__(self, code: int = 0):
            super().__init__(code)
            self.exit_code = code

    class _Typer:
        def __init__(self, *args, **kwargs):
            pass

        def command(self, *args, **kwargs):
            def decorator(fn):
                return fn

            return decorator

        def add_typer(self, *args, **kwargs):
            pass

        def __call__(self, *args, **kwargs):
            pass

    stub.Typer = _Typer
    stub.Option = lambda default=None, *a, **k: default
    stub.Argument = lambda default=None, *a, **k: default
    stub.echo = lambda *a, **k: None
    stub.Exit = _Exit
    _sys.modules["typer"] = stub


try:
    import typer as _real_typer  # noqa: F401
except ImportError:
    _install_typer_stub()
from pvse.cli import main as _cli


@pytest.fixture(autouse=True)
def _restore_event_loop():
    import asyncio as _asyncio

    try:
        prev = _asyncio.get_event_loop_policy().get_event_loop()
    except RuntimeError:
        prev = None
    yield
    if prev is not None and not prev.is_closed():
        _asyncio.set_event_loop(prev)


def test_cli_generate_and_run_pipeline(tmp_path):
    out = tmp_path / "pipelines"
    _cli.generate_pipeline("demo", "story_to_video", out, "Clean Vector", "remotion", "preview")
    assert (out / "demo.yaml").exists() and (out / "demo.config.yaml").exists()
    with pytest.raises(Exception):
        _cli.generate_pipeline("demo", "nope", out, "Clean Vector", "remotion", "preview")

    import pvse.declarative.pipeline as declarative

    calls = []

    class _FakeEngine:
        async def execute(self, pipeline_obj, var_dict):
            calls.append((pipeline_obj.name, var_dict))
            return {}

    mp = pytest.MonkeyPatch()
    mp.setattr(declarative, "create_pipeline_engine", lambda *a, **k: _FakeEngine())
    try:
        _cli.run_pipeline(out / "demo.yaml", ["script=abc", "noequals"], "preview", tmp_path / "o", "remotion", False)
        assert calls[-1][1] == {"script": "abc"}
        _cli.run_pipeline(out / "demo.yaml", [], "preview", tmp_path / "o", "remotion", True)
        assert len(calls) == 2
    finally:
        mp.undo()


def test_cli_validate_commands(tmp_path):
    vsdl_file = tmp_path / "doc.yaml"
    vsdl_file.write_text("{}", encoding="utf-8")
    with pytest.raises(Exception):
        _cli.validate_vsdl(vsdl_file, False)

    from pvse.domain.vsdl.validator import VsdlValidator

    mp = pytest.MonkeyPatch()
    mp.setattr(VsdlValidator, "validate", lambda self, data: (True, []))
    try:
        _cli.validate_vsdl(vsdl_file, True)
    finally:
        mp.undo()

    p = tmp_path / "pipeline.yaml"
    p.write_text("name: demo\n", encoding="utf-8")
    _cli.validate_pipeline(p)
    bad = tmp_path / "bad.yaml"
    bad.write_text("not_a_field: 1\n", encoding="utf-8")
    with pytest.raises(Exception):
        _cli.validate_pipeline(bad)
    _cli.validate_assets_cmd(tmp_path)


def test_cli_asset_and_style_commands(tmp_path):
    project = tmp_path / "proj"
    project.mkdir()
    src = tmp_path / "hero.png"
    src.write_bytes(b"png")
    _cli.asset_create("hero", "character", src, project)
    assert (project / "assets" / "characters" / "hero.png").exists()
    assert (project / "assets" / "characters" / "hero.meta.yaml").exists()
    _cli.asset_list(project, None)
    _cli.asset_list(project, "character")
    _cli.asset_list(project, "unknown")
    _cli.asset_list(tmp_path / "none", None)
    _cli.asset_validate("hero", project)

    _cli.style_list(tmp_path)
    _cli.style_create("my_style", "Clean Vector", project)
    assert (project / "styles" / "my_style.yaml").exists()
    with pytest.raises(Exception):
        _cli.style_create("my_style", "does_not_exist", project)
    _cli.style_list(project)
    _cli.style_show("Clean Vector", project)
    _cli.style_show("my_style", project)
    with pytest.raises(Exception):
        _cli.style_show("missing_style", project)

    exported = tmp_path / "exported.yaml"
    _cli.style_export("Clean Vector", exported, project)
    assert exported.exists()
    exported2 = tmp_path / "exported2.yaml"
    _cli.style_export("my_style", exported2, project)
    assert exported2.exists()
    with pytest.raises(Exception):
        _cli.style_export("nope", tmp_path / "x.yaml", project)

    to_import = tmp_path / "Brand New.yaml"
    to_import.write_text("name: Brand New\ndescription: d\n", encoding="utf-8")
    _cli.style_import(to_import, project)
    assert (project / "styles" / "brand_new.yaml").exists()


def test_cli_codegen_and_dev(tmp_path):
    schema = tmp_path / "schema.json"
    schema.write_text('{"type": "object", "properties": {"name": {"type": "string"}}}', encoding="utf-8")
    _cli.codegen_generate(schema, "python", tmp_path / "gen")
    assert (tmp_path / "gen").exists()
    pipeline = tmp_path / "pipeline.yaml"
    pipeline.write_text("name: demo\n", encoding="utf-8")
    _cli.codegen_pipeline(pipeline, "go", tmp_path / "gen")
    _cli.dev_server("127.0.0.1", 9999, False)


def test_cli_scaffold_commands(tmp_path):
    _cli.generate_project("myproj", tmp_path)
    project = tmp_path / "myproj"
    assert (project / "pyproject.toml").exists()
    assert (project / "README.md").exists()
    assert (project / "config" / "default.yaml").exists()
    assert (project / "assets" / "characters").is_dir()

    styles = tmp_path / "styles"
    _cli.generate_style("brand_style", "Clean Vector", "#ff0000,#00ff00", styles)
    assert (styles / "brand_style.yaml").exists()
    _cli.generate_style("plain_style", "Clean Vector", "", styles)
    assert (styles / "plain_style.yaml").exists()
    with pytest.raises(Exception):
        _cli.generate_style("x", "nope", "", styles)

    out = tmp_path / "plugins"
    _cli.generate_renderer("my_custom_renderer", "remotion", out)
    plugin_dir = out / "my_custom_renderer"
    assert (plugin_dir / "__init__.py").exists()
    assert (plugin_dir / "plugin.yaml").exists()
    _sys.path.insert(0, str(out))
    try:
        mod = _importlib.import_module("my_custom_renderer")
        cls = mod.MyCustomRendererRenderer
        inst = cls()
        assert inst.renderer_id == "my_custom_renderer"
        assert inst.validate({}) == []
        scene = {
            "scene_id": "s1", "duration_frames": 30,
            "canvas": {"width": 1920, "height": 1080, "frame_rate": 30, "background_color": "#000000"},
            "shots": [{"shot_id": "sh1", "start_frame": 0, "end_frame": 30, "layers": [
                {"layer_id": "l1", "asset_ref": {"asset_id": "a1", "version": "v1"}, "z_index": 1, "opacity": 1.0, "animations": []},
                {"layer_id": "l2", "asset_ref": {"asset_id": "missing", "version": "v9"}},
            ]}],
        }
        from pvse.renderer.interface import RenderProfile as _RP
        profile = _RP(name="p", width=1920, height=1080, frame_rate=30, quality_preset="draft", enable_effects=True, enable_shadows=False)
        estimate = inst.estimate(scene, profile)
        assert estimate.estimated_frames == 30 and estimate.supported is True
        compiled = inst.compile(scene, lambda a, v: "/a1.svg" if a == "a1" else (_ for _ in ()).throw(KeyError(a)))
        assert compiled["props"]["shots"][0]["layers"][0]["asset_path"] == "/a1.svg"
        assert compiled["warnings"] == ["Asset missing:v9 not resolved"]
    finally:
        _sys.path.remove(str(out))
        _sys.modules.pop("my_custom_renderer", None)
        _sys.modules.pop("my_custom_renderer.my_custom_renderer", None)


# --- Core service layer tests ---

from pvse.core.asset_service import AssetService
from pvse.core.scene_service import SceneService
from pvse.core.project_service import ProjectService
from pvse.core.approval_service import ApprovalService
from pvse.core.render_service import RenderService
from pvse.domain.cache.content_cache import ContentCache


class _AsyncAssetRepo(_SyncAssetRepo):
    async def get_by_id(self, asset_id):
        return self.assets.get(asset_id)

    async def list_by_project(self, project_id, type_filter=None):
        return [a for a in self.assets.values()
                if a.get("project_id") == project_id and (type_filter is None or a["type"] == type_filter)]


class _AsyncAssetVersionRepo(_SyncAssetVersionRepo):
    async def list_by_asset(self, asset_id):
        return [v for v in self.versions.values() if v["asset_id"] == asset_id]


async def test_core_asset_service():
    assets = _AsyncAssetRepo()
    versions = _AsyncAssetVersionRepo()
    svc = AssetService(assets, versions)

    created = await svc.create_asset("proj1", "character", "Hero", "desc")
    assert created["name"] == "Hero" and created["status"] == "active"
    aid = created["asset_id"]

    got = await svc.get_asset(aid)
    assert got["name"] == "Hero" and got["versions"] == []
    assert await svc.get_asset("missing") is None

    files = [{"storage_uri": "s3://x", "mime_type": "image/png", "size_bytes": 1,
              "checksum_sha256": "abc", "role": "image"}]
    v = await svc.create_asset_version(aid, "v1.0.0", {"k": 1}, files)
    assert v["version"] == "v1.0.0" and v["status"] == "draft"
    approved = await svc.approve_asset_version(v["version_id"], "user1")
    assert approved["status"] == "approved"

    listed = await svc.list_assets("proj1")
    assert len(listed) == 1 and listed[0]["name"] == "Hero"
    assert await svc.list_assets("proj1", "prop") == []


class _FakeSceneRepo:
    def __init__(self):
        self.scenes = {}

    async def create(self, data):
        rec = dict(data)
        rec["scene_id"] = "s1"
        rec["created_at"] = "t0"
        rec["updated_at"] = "t0"
        self.scenes[rec["scene_id"]] = rec
        return rec

    async def get_by_id(self, sid):
        return self.scenes.get(sid)

    async def update_vsdl(self, sid, doc, errors):
        rec = self.scenes.get(sid)
        if not rec:
            return None
        rec["vsdl_document"] = doc
        rec["validation_errors"] = errors
        rec["updated_at"] = "t1"
        return rec


class _FakeShotRepo:
    async def list_by_scene(self, sid):
        return [{"shot_id": "sh1", "shot_index": 0, "start_frame": 0, "end_frame": 10}]


class _FakeValidator:
    def validate(self, doc):
        if doc.get("invalid"):
            return False, ["bad"]
        return True, []


async def test_core_scene_service():
    repo = _FakeSceneRepo()
    svc = SceneService(repo, _FakeShotRepo(), _FakeValidator())

    scene, errors = await svc.create_scene(
        "seq1", "Opening", 90, 30, 1920, 1080, {"shots": []})
    assert errors == [] and scene["title"] == "Opening" and scene["scene_id"] == "s1"

    got = await svc.get_scene("s1")
    assert got["title"] == "Opening" and len(got["shots"]) == 1
    assert await svc.get_scene("missing") is None

    assert await svc.validate_vsdl({"shots": []}) == (True, [])
    assert await svc.validate_vsdl({"invalid": True}) == (False, ["bad"])

    updated, errs = await svc.update_scene_vsdl("s1", {"shots": []})
    assert errs == [] and updated["scene_id"] == "s1"
    with pytest.raises(ValueError):
        await svc.update_scene_vsdl("missing", {})


class _FakeProjectRepo:
    def __init__(self):
        self.projects = {}

    async def get_by_slug(self, slug):
        for p in self.projects.values():
            if p["slug"] == slug:
                return p
        return None

    async def create(self, data):
        rec = dict(data)
        rec["project_id"] = "p1"
        rec["created_at"] = "t0"
        rec["updated_at"] = "t0"
        self.projects[rec["project_id"]] = rec
        return rec

    async def get_by_id(self, pid):
        return self.projects.get(pid)

    async def update(self, pid, updates):
        rec = self.projects.get(pid)
        if not rec:
            return None
        rec.update(updates)
        rec["updated_at"] = "t1"
        return rec

    async def archive(self, pid):
        rec = self.projects.get(pid)
        if not rec:
            return False
        rec["status"] = "archived"
        return True

    async def list_by_owner(self, owner_id, status=None, limit=50, offset=0):
        return [p for p in self.projects.values()
                if p.get("owner_id") == owner_id and (status is None or p["status"] == status)]


async def test_core_project_service():
    repo = _FakeProjectRepo()
    svc = ProjectService(repo)

    created = await svc.create_project("Demo", "demo", "u1", description="d", settings={"a": 1})
    assert created["slug"] == "demo" and created["status"] == "active"
    with pytest.raises(ValueError):
        await svc.create_project("Demo", "demo", "u1")

    got = await svc.get_project("p1")
    assert got["name"] == "Demo" and got["settings"] == {"a": 1}
    assert await svc.get_project("missing") is None

    upd = await svc.update_project("p1", {"name": "New"})
    assert upd["status"] == "active"
    assert await svc.update_project("missing", {}) is None

    assert await svc.list_projects("u1") and len(await svc.list_projects("u1", "active")) == 1
    assert await svc.archive_project("p1") is True
    assert await svc.archive_project("missing") is False


class _FakeApprovalRepo:
    def __init__(self):
        self.rows = {}
        self.decided = None

    async def create(self, data):
        rec = dict(data)
        rec["approval_id"] = "a1"
        rec["requested_at"] = "t0"
        self.rows["a1"] = rec
        return rec

    async def decide(self, approval_id, decision, decided_by, comments=None):
        rec = self.rows.get(approval_id)
        if not rec:
            return None
        rec["decision"] = decision
        rec["decided_by"] = decided_by
        rec["decided_at"] = "t1"
        self.decided = (decision, decided_by, comments)
        return rec

    async def list_by_object(self, object_type, object_id):
        return list(self.rows.values())


async def test_core_approval_service():
    repo = _FakeApprovalRepo()
    svc = ApprovalService(repo)

    req = await svc.request_approval("p1", "asset", "o1", "v1", "u1")
    assert req["decision"] == "pending" and req["approval_id"] == "a1"

    pending = await svc.get_pending_approvals("p1")
    assert len(pending) == 1 and pending[0]["approval_id"] == "a1"

    res = await svc.decide_approval("a1", "approved", "u2", "ok")
    assert res["decision"] == "approved" and res["decided_by"] == "u2"
    assert repo.decided == ("approved", "u2", "ok")

    assert await svc.get_pending_approvals("p1") == []
    with pytest.raises(ValueError):
        await svc.decide_approval("missing", "approved", "u2")


class _FakeRenderJobs:
    def __init__(self):
        self.jobs = {}
        self.by_hash = {}

    async def create(self, data):
        rec = dict(data)
        rec["job_id"] = "j1"
        rec["created_at"] = "t0"
        self.jobs["j1"] = rec
        return rec

    def get_by_input_hash(self, input_hash):
        return self.by_hash.get(input_hash)

    async def get_by_id(self, job_id):
        return self.jobs.get(job_id)

    async def cancel(self, job_id):
        return job_id in self.jobs


class _FakeEstimate:
    estimated_frames = 90
    estimated_cpu_seconds = 4.5
    peak_memory_mb = 100
    temp_storage_mb = 50
    supported = True
    warnings = ["w"]


class _FakeAdapter:
    renderer_id = "fake"
    supported_profiles = ["preview"]

    def estimate(self, doc, profile):
        return _FakeEstimate()


class _FakeRenderRegistry:
    def __init__(self, adapter):
        self.adapter = adapter

    def get(self, renderer_id):
        return self.adapter if renderer_id == "fake" else None

    def select(self, profile_name):
        return self.adapter if profile_name == "preview" else None


async def test_core_render_service():
    jobs = _FakeRenderJobs()
    svc = RenderService(jobs, ContentCache(jobs), _FakeRenderRegistry(_FakeAdapter()))

    sub = await svc.submit_render("p1", None, "fake", "preview", 1, "h1")
    assert sub["status"] == "queued" and sub["cached"] is False

    jobs.by_hash["h2"] = {"job_id": "cached1", "output_uri": "u"}
    cached = await svc.submit_render("p1", None, "fake", "preview", 1, "h2")
    assert cached["cached"] is True and cached["job_id"] == "cached1"

    with pytest.raises(ValueError):
        await svc.submit_render("p1", None, "nope", "preview", 1, "h3")
    with pytest.raises(ValueError):
        await svc.submit_render("p1", None, "fake", "master", 1, "h3")

    st = await svc.get_render_status("j1")
    assert st["status"] == "queued" and st["progress_percent"] == 0.0
    assert await svc.get_render_status("missing") is None

    jobs.jobs["j1"].update({"frames_total": 10, "frames_completed": 5, "scene_id": "s1"})
    st = await svc.get_render_status("j1")
    assert st["progress_percent"] == 50.0 and st["scene_id"] == "s1"

    assert await svc.cancel_render("j1") is True
    assert await svc.cancel_render("missing") is False

    est = await svc.estimate_render({"duration_frames": 10, "shots": []}, "preview")
    assert est["renderer_id"] == "fake" and est["estimated_frames"] == 90

    svc2 = RenderService(jobs, ContentCache(jobs))
    fallback = await svc2.estimate_render({"duration_frames": 10, "shots": [{"layers": [1, 2]}]}, "master")
    assert fallback["estimated_frames"] == 10 and fallback["peak_memory_mb"] == 100
    est2 = await svc2.estimate_render({"duration_frames": 10, "shots": [{"layers": [1]}]}, "preview")
    assert est2["supported"] is True
