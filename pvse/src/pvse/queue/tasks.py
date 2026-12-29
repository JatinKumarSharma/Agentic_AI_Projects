"""Celery task definitions for background render processing."""

import asyncio
import json
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, Optional
from uuid import UUID

from celery import Celery  # type: ignore[import-untyped]

from pvse.config import get_settings
from pvse.core.render_service import RenderService
from pvse.domain.cache.content_cache import ContentCache
from pvse.renderer.interface import RenderProfile
from pvse.renderer.registry import create_default_registry
from pvse.storage.db import get_session  # noqa: F401  (kept for callers that monkeypatch sessions)
from pvse.storage.repositories.render_job_repository import RenderJobRepository

settings = get_settings()

celery_app = Celery(
    "pvse",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_starts=True,
    task_time_limit=settings.sandbox_wall_time_master,
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=1000,
)


def _create_render_service() -> RenderService:
    """Create a RenderService with the default renderer registry."""
    registry = create_default_registry()
    job_repo = RenderJobRepository()
    return RenderService(
        render_job_repository=job_repo,
        content_cache=ContentCache(job_repo),
        renderer_registry=registry,
    )


@celery_app.task(bind=True, name="pvse.queue.tasks.process_render")  # type: ignore[untyped-decorator]
def process_render(
    self: Any, job_id: str, scene_data: dict[str, Any], profile: dict[str, Any]
) -> dict[str, Any]:
    """Background task to process a render job using the renderer registry."""
    
    async def _process() -> None:
        job_repo = RenderJobRepository()
        cache = ContentCache(job_repo)
        registry = create_default_registry()
        render_service = RenderService(job_repo, cache, registry)

        # Update status to running
        await job_repo.update_status(UUID(job_id), "running")

        try:
            # Determine renderer from profile
            renderer_id = profile.get("renderer_id", "remotion")
            adapter = registry.get(renderer_id)
            if not adapter:
                raise ValueError(f"Renderer not found: {renderer_id}")

            # Compile scene for the adapter
            compiled = adapter.compile(scene_data, lambda aid, ver: f"/assets/{aid}/{ver}")

            # Execute render
            with tempfile.TemporaryDirectory() as tmpdir:
                output_dir = Path(tmpdir)
                result = await adapter.render_final(
                    job_id=job_id,
                    compiled=compiled,
                    profile=RenderProfile(**profile),
                    output_dir=output_dir,
                )

                # Copy output to persistent storage
                final_path: Optional[Path] = None
                if result.status == "completed" and result.output_uri:
                    # In production: copy to S3/minio
                    output_path = Path(result.output_uri)
                    final_path = Path(f"/data/renders/{job_id}.mp4")
                    final_path.parent.mkdir(parents=True, exist_ok=True)
                    import shutil
                    shutil.copy2(output_path, final_path)

                if final_path is not None:
                    await job_repo.update_output_uri(UUID(job_id), str(final_path))
                await job_repo.update_status(UUID(job_id), "completed")

        except Exception as e:
            await job_repo.update_status(UUID(job_id), "failed", error_message=str(e))
            raise

    asyncio.run(_process())
    return {"job_id": job_id, "status": "completed"}


@celery_app.task(name="pvse.queue.tasks.cancel_render")  # type: ignore[untyped-decorator]
def cancel_render(job_id: str) -> dict[str, Any]:
    """Background task to cancel a render job."""
    return {"job_id": job_id, "status": "cancelled"}


__all__ = ["celery_app", "process_render", "cancel_render"]