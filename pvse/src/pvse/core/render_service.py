"""Render service - business logic for render job management."""

from typing import Any, Dict, Optional
from uuid import UUID

from pvse.domain.cache.content_cache import ContentCache
from pvse.renderer.interface import RenderProfile
from pvse.renderer.registry import RendererRegistry
from pvse.storage.repositories.render_job_repository import RenderJobRepository


class RenderService:
    """Service layer for render operations."""

    def __init__(
        self,
        render_job_repository: RenderJobRepository,
        content_cache: ContentCache,
        renderer_registry: Optional[RendererRegistry] = None,
    ) -> None:
        self._jobs = render_job_repository
        self._cache = content_cache
        self._registry = renderer_registry

    @staticmethod
    def _profile_for(profile_name: str) -> RenderProfile:
        """Synthesize a RenderProfile for common profile names."""
        resolutions = {
            "draft": (1920, 1080),
            "preview": (1920, 1080),
            "review": (1920, 1080),
            "production": (3840, 2160),
            "master": (7680, 4320),
        }
        width, height = resolutions.get(profile_name, (1920, 1080))
        return RenderProfile(
            name=profile_name,
            width=width,
            height=height,
            frame_rate=30,
            quality_preset=profile_name,
            enable_effects=False,
            enable_shadows=True,
        )

    def _validate_renderer(self, renderer_id: str, profile_name: str) -> None:
        """Validate renderer_id and profile_name against the registry."""
        if self._registry is None:
            return
        adapter = self._registry.get(renderer_id)
        if adapter is None:
            raise ValueError(f"Unknown renderer: {renderer_id}")
        if profile_name not in adapter.supported_profiles:
            raise ValueError(
                f"Renderer {renderer_id} does not support profile {profile_name}"
            )

    async def submit_render(
        self,
        project_id: UUID,
        scene_id: Optional[UUID],
        renderer_id: str,
        profile_name: str,
        priority: int,
        input_hash: str,
    ) -> dict[str, Any]:
        """Submit a render job. Checks cache first for duplicate work."""
        # Validate against the registry when one is configured
        self._validate_renderer(renderer_id, profile_name)

        # Check cache - if same input_hash already completed, return cached result
        cached = await self._cache.lookup(input_hash)
        if cached:
            return {
                "job_id": cached["job_id"],
                "status": "completed",
                "input_hash": input_hash,
                "cached": True,
                "output_uri": cached.get("output_uri"),
            }

        job = await self._jobs.create({
            "project_id": str(project_id),
            "scene_id": str(scene_id) if scene_id else None,
            "renderer_id": renderer_id,
            "profile_name": profile_name,
            "status": "queued",
            "priority": priority,
            "input_hash": input_hash,
        })

        return {
            "job_id": str(job["job_id"]),
            "status": job["status"],
            "input_hash": job["input_hash"],
            "cached": False,
        }

    async def get_render_status(self, job_id: UUID) -> Optional[dict[str, Any]]:
        """Get render job status."""
        job = await self._jobs.get_by_id(job_id)
        if not job:
            return None
        progress = 0.0
        if job.get("frames_total") and job.get("frames_total", 0) > 0:
            progress = round((job.get("frames_completed", 0) / job["frames_total"]) * 100, 2)
        return {
            "job_id": str(job["job_id"]),
            "project_id": str(job["project_id"]),
            "scene_id": str(job["scene_id"]) if job.get("scene_id") else None,
            "renderer_id": job["renderer_id"],
            "profile_name": job["profile_name"],
            "status": job["status"],
            "priority": job["priority"],
            "input_hash": job["input_hash"],
            "output_uri": job.get("output_uri"),
            "frames_total": job.get("frames_total"),
            "frames_completed": job.get("frames_completed", 0),
            "progress_percent": progress,
            "error_message": job.get("error_message"),
            "error_code": job.get("error_code"),
            "started_at": job.get("started_at"),
            "completed_at": job.get("completed_at"),
            "created_at": job["created_at"],
        }

    async def cancel_render(self, job_id: UUID) -> bool:
        """Cancel a render job."""
        return await self._jobs.cancel(job_id)

    async def estimate_render(
        self,
        vsdl_document: dict[str, Any],
        profile_name: str,
    ) -> dict[str, Any]:
        """Estimate render cost and time.

        Uses the selected adapter's estimate when a registry is configured.
        """
        if self._registry is not None:
            adapter = self._registry.select(profile_name)
            if adapter is not None:
                estimate = adapter.estimate(vsdl_document, self._profile_for(profile_name))
                return {
                    "estimated_frames": estimate.estimated_frames,
                    "estimated_cpu_seconds": estimate.estimated_cpu_seconds,
                    "peak_memory_mb": estimate.peak_memory_mb,
                    "temp_storage_mb": estimate.temp_storage_mb,
                    "supported": estimate.supported,
                    "warnings": estimate.warnings,
                    "renderer_id": adapter.renderer_id,
                }

        # Fallback heuristic (Phase 0)
        duration_frames = vsdl_document.get("duration_frames", 0)
        shot_count = len(vsdl_document.get("shots", []))
        layer_count = sum(len(s.get("layers", [])) for s in vsdl_document.get("shots", []))

        # Phase 0: Simple estimation formula
        estimated_seconds = duration_frames * 0.5  # 0.5s per frame at 1080p
        peak_memory_mb = layer_count * 50  # 50MB per layer

        return {
            "estimated_frames": duration_frames,
            "estimated_cpu_seconds": estimated_seconds,
            "peak_memory_mb": peak_memory_mb,
            "temp_storage_mb": duration_frames * 5,
            "supported": True,
            "warnings": [],
        }


__all__ = ["RenderService"]
