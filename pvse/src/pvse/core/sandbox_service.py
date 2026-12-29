"""Sandbox service - manages isolated render worker containers."""

from typing import Any, Dict, Optional
from uuid import UUID

from pvse.config import get_settings


class SandboxService:
    """Manages sandboxed render worker containers."""

    def __init__(self) -> None:
        self._workers: Dict[str, dict[str, Any]] = {}
        settings = get_settings()
        self._max_workers = settings.sandbox_worker_pool_size

    async def acquire_worker(self) -> Optional[dict[str, Any]]:
        """Acquire an available sandbox worker."""
        settings = get_settings()
        if len(self._workers) >= self._max_workers:
            return None
        worker_id = f"worker_{len(self._workers) + 1}"
        self._workers[worker_id] = {
            "id": worker_id,
            "status": "idle",
            "cpu_limit": settings.sandbox_cpu_limit,
            "memory_limit": settings.sandbox_memory_limit,
        }
        return self._workers[worker_id]

    async def release_worker(self, worker_id: str) -> None:
        """Release a sandbox worker back to the pool."""
        if worker_id in self._workers:
            self._workers[worker_id]["status"] = "idle"

    async def execute_render(
        self,
        job_id: UUID,
        remotion_props: dict[str, Any],
        profile: dict[str, Any],
        limits: dict[str, Any],
    ) -> dict[str, Any]:
        """Execute a render in a sandbox container.

        Phase 0: Simplified - returns a mock result.
        Phase 1+: Actual container orchestration with Docker/podman.
        """
        return {
            "job_id": str(job_id),
            "status": "completed",
            "output_uri": None,
            "frames_rendered": remotion_props.get("duration_frames", 0),
            "duration_seconds": 0.0,
            "peak_memory_mb": 0,
            "errors": [],
            "warnings": ["Sandbox execution not yet implemented in Phase 0"],
            "metadata": {},
        }

    async def cancel_execution(self, job_id: UUID) -> bool:
        """Cancel a running sandbox execution."""
        return True

    async def get_worker_pool_stats(self) -> dict[str, Any]:
        """Get worker pool statistics."""
        active = sum(1 for w in self._workers.values() if w["status"] == "busy")
        return {
            "active_workers": active,
            "max_workers": self._max_workers,
            "idle_workers": len(self._workers) - active,
        }


__all__ = ["SandboxService"]