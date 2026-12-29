"""Unit tests for the Renderer Registry and external engine adapters."""

import os
from pathlib import Path

import pytest

from pvse.renderer.registry import RendererRegistry, create_default_registry
from pvse.renderer.remotion.adapter import RemotionAdapter
from pvse.renderer.blender.adapter import BlenderAdapter
from pvse.renderer.rive.adapter import RiveAdapter
from pvse.renderer.interface import RenderProfile


def _profile(name="draft"):
    return RenderProfile(
        name=name,
        width=1920,
        height=1080,
        frame_rate=30,
        quality_preset="preview",
        enable_effects=False,
        enable_shadows=True,
    )


def _scene_doc():
    return {
        "schema_version": "1.0.0",
        "scene_id": "s1",
        "duration_frames": 30,
        "shots": [
            {
                "shot_id": "shot_1",
                "start_frame": 0,
                "end_frame": 30,
                "camera": {"type": "establishing", "movement": {"type": "static"}},
                "layers": [],
            },
        ],
    }


def test_register_and_get():
    reg = RendererRegistry([RemotionAdapter()])
    assert reg.get("remotion") is not None
    assert reg.get("blender") is None
    assert len(reg.list()) == 1


def test_default_registry_contains_all_engines():
    reg = create_default_registry()
    ids = {a.renderer_id for a in reg.list()}
    assert ids == {"remotion", "blender", "manim", "rive"}


def test_select_by_profile():
    reg = create_default_registry()
    # Rive is the preferred engine (vector motion graphics, 2D and 3D)
    adapter = reg.select("draft")
    assert adapter is not None
    assert adapter.renderer_id == "rive"
    # Only Remotion supports the master profile
    master = reg.select("master")
    assert master is not None
    assert master.renderer_id == "remotion"


def test_rive_supports_2d_and_3d_vector_graphics():
    adapter = RiveAdapter()
    caps = adapter.capabilities
    assert caps["supports_vector"] is True
    assert caps["supports_3d"] is True
    assert caps["supports_camera_movement"] is True


def test_blender_estimate_and_compile():
    adapter = BlenderAdapter()
    scene = _scene_doc()
    estimate = adapter.estimate(scene, _profile())
    assert estimate.supported is True
    assert estimate.estimated_frames == 30
    compiled = adapter.compile(scene, lambda a, v: f"/{a}/{v}")
    assert compiled["engine"] == "blender"
    assert compiled["input_hash"].startswith("sha256:")


def test_rive_validate_allows_camera_movement():
    adapter = RiveAdapter()
    scene = _scene_doc()
    scene["shots"][0]["camera"]["movement"] = {"type": "push_in"}
    assert adapter.validate(scene) == []


def test_blender_validate_flags_unsupported_format():
    adapter = BlenderAdapter()
    scene = _scene_doc()
    scene["shots"][0]["layers"] = [
        {"layer_id": "l0", "asset_ref": {"asset_id": "a1", "version": "v1", "format": "svg"}}
    ]
    assert adapter.validate(scene) != []


async def test_blender_render_compilation_and_estimate():
    """Test that Blender adapter compiles scenes and estimates correctly."""
    adapter = BlenderAdapter()
    scene = _scene_doc()
    
    # Test compilation
    compiled = adapter.compile(scene, lambda a, v: f"/{a}/{v}")
    assert compiled["engine"] == "blender"
    assert "scene" in compiled
    assert compiled["scene"]["duration_frames"] == 30
    assert compiled["input_hash"].startswith("sha256:")
    
    # Test estimate
    estimate = adapter.estimate(scene, _profile())
    assert estimate.supported is True
    assert estimate.estimated_frames == 30


async def test_blender_render_preview_stub():
    """Test that Blender adapter can be instantiated and methods exist."""
    adapter = BlenderAdapter()
    # Adapter should have the required methods
    assert hasattr(adapter, "render_preview")
    assert hasattr(adapter, "render_final")
    assert hasattr(adapter, "_render_with_blender")
    # Check it's no longer the stub ExternalEngineAdapter
    assert adapter.BLENDER_EXE is not None
    assert os.path.exists(adapter.BLENDER_EXE)


__all__ = [
    "test_register_and_get",
    "test_default_registry_contains_all_engines",
    "test_select_by_profile",
    "test_blender_estimate_and_compile",
    "test_rive_validate_allows_camera_movement",
    "test_rive_supports_2d_and_3d_vector_graphics",
    "test_blender_validate_flags_unsupported_format",
    "test_blender_render_compilation_and_estimate",
    "test_blender_render_preview_stub",
]


# --- Coverage for renderer selection, resolver and adapter paths ---

import asyncio
import json

import pytest

from pvse.renderer.external_base import ExternalEngineAdapter
from pvse.renderer.interface import RenderEstimate, RenderProfile, RenderResult, RendererAdapter
from pvse.renderer.manim.adapter import ManimAdapter
from pvse.renderer.remotion.resolver import AssetResolver
from pvse.renderer.selection import MINIMUM_ACCEPTABLE_SCORE, _score_adapter, select_renderer


class _StubAdapter(RendererAdapter):
    def __init__(self, rid="stub", profiles=("draft",), caps=None, unsupported=()):
        self._id = rid
        self._profiles = list(profiles)
        self._caps = caps if caps is not None else {"cpu_only": True, "supports_vector": True, "max_resolution": {"width": 1920, "height": 1080}}
        self._unsupported = list(unsupported)

    @property
    def renderer_id(self):
        return self._id

    @property
    def supported_profiles(self):
        return self._profiles

    @property
    def capabilities(self):
        return self._caps

    def validate(self, scene_doc):
        return list(self._unsupported)

    def estimate(self, scene_doc, profile):
        return RenderEstimate(estimated_frames=1, estimated_cpu_seconds=1.0, peak_memory_mb=1, temp_storage_mb=1, supported=True)

    def compile(self, scene_doc, asset_resolver):
        return {}

    async def render_preview(self, job_id, compiled, profile, output_dir):
        return RenderResult(job_id=job_id, status="completed", output_uri=None, frames_rendered=1, duration_seconds=0.0, peak_memory_mb=0, errors=[], warnings=[], metadata={})

    async def render_final(self, job_id, compiled, profile, output_dir):
        return await self.render_preview(job_id, compiled, profile, output_dir)

    async def cancel(self, job_id):
        return True

    async def get_status(self, job_id):
        return await self.render_preview(job_id, {}, None, None)

    async def cleanup(self, job_id):
        return None


def test_select_renderer_algorithm():
    profile = _profile("draft")
    good = _StubAdapter("good")
    other_profile = _StubAdapter("other", profiles=("master",))
    best, warnings = select_renderer({}, profile, [good, other_profile])
    assert best is good and warnings == []

    with pytest.raises(ValueError):
        select_renderer({}, profile, [other_profile])

    plain = _StubAdapter("plain", caps={})
    assert _score_adapter(plain, {}, profile, []) == 10.0
    with pytest.raises(ValueError, match="below minimum acceptable"):
        select_renderer({}, profile, [_StubAdapter("penalised", caps={}, unsupported=["a", "b", "c"])])

    curated = _StubAdapter("curated", caps={"cpu_only": True, "supports_vector": True, "supports_camera_movement": True, "max_resolution": {"width": 3840}})
    assert _score_adapter(curated, {}, profile, ["w"]) == 10.0 - 5.0 + 5.0 + 3.0 + 2.0 + 2.0
    assert MINIMUM_ACCEPTABLE_SCORE == 0.0


def test_asset_resolver():
    resolver = AssetResolver({"a1:v1.0.0": "/assets/a1.svg"})
    assert resolver.resolve("a1", "v1.0.0") == "/assets/a1.svg"
    with pytest.raises(KeyError):
        resolver.resolve("missing", "v1")


def test_remotion_validate_estimate_and_compile():
    adapter = RemotionAdapter()
    scene = _scene_doc()
    scene["canvas"] = {"width": 1920, "height": 1080, "frame_rate": 30, "background_color": "#111111"}
    scene["shots"][0]["camera"] = {"type": "perspective"}
    scene["shots"][0]["layers"] = [
        {"layer_id": "l1", "asset_ref": {"asset_id": "a1", "version": "v1"}, "z_index": 2, "opacity": 0.5, "animations": [{"p": 1}]},
        {"layer_id": "l2", "asset_ref": {"asset_id": "missing", "version": "v9"}},
    ]
    warnings = adapter.validate(scene)
    assert len(warnings) == 1 and "perspective" in warnings[0]

    est = adapter.estimate(scene, _profile("draft"))
    assert est.estimated_frames == 30 and est.supported is True

    def resolver(asset_id, version):
        if asset_id == "a1":
            return "/assets/a1.svg"
        raise KeyError(asset_id)

    compiled = adapter.compile(scene, resolver)
    assert compiled["remotion_props"]["canvas"]["width"] == 1920
    assert compiled["remotion_props"]["shots"][0]["layers"][0]["asset_path"] == "/assets/a1.svg"
    assert compiled["asset_map"] == {"a1:v1": "/assets/a1.svg"}
    assert compiled["warnings"] == ["Asset missing:v9 not resolved"]
    assert compiled["input_hash"].startswith("sha256:")

    minimal = adapter.compile({"shots": []}, resolver)
    assert minimal["remotion_props"]["canvas"]["background_color"] == "#000000"
    assert minimal["remotion_props"]["frame_rate"] == 30


class _Stream:
    async def read(self):
        return b""


class _Proc:
    def __init__(self, stdout, stderr=b"", exc=None):
        self.stdout = _Stream()
        self.stderr = _Stream()
        self._stdout = stdout
        self._stderr = stderr
        self._exc = exc

    async def communicate(self, input=None):
        if self._exc:
            raise self._exc
        return self._stdout, self._stderr


async def test_remotion_render_preview_and_final(monkeypatch, tmp_path):
    adapter = RemotionAdapter()
    profile = _profile("draft")
    compiled = {"remotion_props": {"duration_frames": 30, "scene": {"id": "s"}, "shots": []}}

    async def fake_exec(*args, **kwargs):
        return _Proc(json.dumps({"type": "render_complete", "status": "completed", "output_uri": "file:///out.mp4", "frames_rendered": 30, "warnings": ["w"]}).encode())

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_exec)
    result = await adapter.render_preview("job1", compiled, profile, tmp_path)
    assert result.status == "completed" and result.output_uri == "file:///out.mp4"
    assert result.metadata["preview"] is True
    assert result.warnings == ["w"]

    async def fake_fail(*args, **kwargs):
        return _Proc(json.dumps({"type": "render_complete", "status": "failed", "errors": ["bad frames"]}).encode())

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_fail)
    result = await adapter.render_final("job2", compiled, profile, tmp_path)
    assert result.status == "failed" and result.errors == ["bad frames"]

    async def fake_noise(*args, **kwargs):
        return _Proc(b"not json at all", stderr=b"stderr text")

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_noise)
    result = await adapter.render_preview("job3", compiled, profile, tmp_path)
    assert result.status == "failed" and "stderr text" in result.errors[0]

    async def fake_boom(*args, **kwargs):
        return _Proc(b"", exc=OSError("cannot spawn"))

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_boom)
    result = await adapter.render_preview("job4", compiled, profile, tmp_path)
    assert result.status == "failed" and "cannot spawn" in result.errors[0]

    broken = {"remotion_props": {"duration_frames": 5, "shots": []}}
    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_exec)
    result = await adapter.render_preview("job5", broken, profile, tmp_path)
    assert result.status == "completed"

    assert await adapter.cancel("job") is True
    status = await adapter.get_status("job")
    assert status.status == "completed"
    await adapter.cleanup("job")


class _ConcreteExternal(ExternalEngineAdapter):
    renderer_id = "concrete"
    supported_profiles = ["draft"]

    @property
    def capabilities(self):
        return {}

    def validate(self, scene_doc):
        return []

    def estimate(self, scene_doc, profile):
        return RenderEstimate(estimated_frames=1, estimated_cpu_seconds=1.0, peak_memory_mb=1, temp_storage_mb=1, supported=True)

    def compile(self, scene_doc, asset_resolver):
        return {}


async def test_external_adapters_unavailable(tmp_path):
    adapter = _ConcreteExternal("engine")
    assert isinstance(adapter, RendererAdapter)
    res = await adapter.render_preview("j", {}, _profile(), tmp_path)
    assert res.status == "failed" and res.errors
    res2 = await adapter.render_final("j", {}, _profile(), tmp_path)
    assert res2.status == "failed"
    assert await adapter.cancel("j") is False
    status = await adapter.get_status("j")
    assert status.status == "failed"
    await adapter.cleanup("j")

    for cls in (BlenderAdapter, ManimAdapter, RiveAdapter):
        inst = cls()
        scene = _scene_doc()
        caps = inst.capabilities
        assert isinstance(caps, dict) and caps
        assert isinstance(inst.validate(scene), list)
        est = inst.estimate(scene, _profile())
        assert est.estimated_frames == 30
        assert isinstance(inst.compile(scene, lambda a, v: "/path"), dict)
