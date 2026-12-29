"""Unit tests for RenderService registry integration."""

import pytest

from pvse.core.render_service import RenderService
from pvse.renderer.registry import create_default_registry


class _StubJobRepository:
    async def create(self, data):
        data.setdefault("job_id", "job-1")
        data.setdefault("status", "queued")
        return data


class _StubCache:
    def lookup(self, input_hash):
        return None


def _scene_doc():
    return {
        "schema_version": "1.0.0",
        "scene_id": "s1",
        "duration_frames": 30,
        "shots": [
            {"shot_id": "shot_1", "start_frame": 0, "end_frame": 30,
             "camera": {"type": "establishing", "movement": {"type": "static"}},
             "layers": []},
        ],
    }


def _make_service():
    return RenderService(
        render_job_repository=_StubJobRepository(),
        content_cache=_StubCache(),
        renderer_registry=create_default_registry(),
    )


async def test_submit_unknown_renderer_raises():
    service = _make_service()
    with pytest.raises(ValueError, match="Unknown renderer"):
        await service.submit_render(
            project_id=None,
            scene_id=None,
            renderer_id="unknown-engine",
            profile_name="draft",
            priority=0,
            input_hash="h1",
        )


async def test_submit_unsupported_profile_raises():
    service = _make_service()
    with pytest.raises(ValueError, match="does not support profile"):
        await service.submit_render(
            project_id=None,
            scene_id=None,
            renderer_id="blender",
            profile_name="master",
            priority=0,
            input_hash="h1",
        )


async def test_estimate_render_uses_registry_adapter():
    service = _make_service()
    result = await service.estimate_render(_scene_doc(), "draft")
    # Rive is the preferred engine (vector motion graphics, 2D and 3D)
    assert result["renderer_id"] == "rive"
    assert result["estimated_frames"] == 30
    assert result["supported"] is True


async def test_estimate_render_unknown_profile_falls_back():
    service = _make_service()
    result = await service.estimate_render(_scene_doc(), "nonexistent")
    # No adapter supports "nonexistent" -> heuristic fallback
    assert "renderer_id" not in result
    assert result["estimated_frames"] == 30


__all__ = [
    "test_submit_unknown_renderer_raises",
    "test_submit_unsupported_profile_raises",
    "test_estimate_render_uses_registry_adapter",
    "test_estimate_render_unknown_profile_falls_back",
]
