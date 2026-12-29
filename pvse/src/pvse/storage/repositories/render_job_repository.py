"""Render job repository - CRUD operations for render jobs using in-memory store."""

from typing import Any, Dict, List, Optional
from uuid import UUID

from pvse.storage.db import _store


class RenderJobRepository:
    """Repository for render job CRUD operations using in-memory store."""

    TABLE = "render_jobs"

    async def create(self, job_data: Dict[str, Any]) -> dict[str, Any]:
        """Create a new render job."""
        return _store.create(self.TABLE, job_data)

    async def get_by_id(self, job_id: UUID) -> Optional[dict[str, Any]]:
        """Get a render job by ID."""
        return _store.get(self.TABLE, str(job_id))

    async def list_by_project(
        self,
        project_id: UUID,
        status_filter: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> List[dict[str, Any]]:
        """List render jobs by project."""
        records = _store.list(self.TABLE)
        filtered = [
            r for r in records
            if r.get("project_id") == str(project_id)
            and (status_filter is None or r.get("status") == status_filter)
        ]
        filtered.sort(key=lambda r: r.get("created_at", ""), reverse=True)
        return filtered[offset:offset + limit]

    async def list_by_scene(self, scene_id: UUID) -> List[dict[str, Any]]:
        """List render jobs by scene."""
        records = _store.list(self.TABLE)
        return [r for r in records if r.get("scene_id") == str(scene_id)]

    async def get_by_input_hash(self, input_hash: str) -> Optional[dict[str, Any]]:
        """Get the most recent completed render job by input hash (cache lookup)."""
        records = _store.list(self.TABLE)
        matching = [
            r for r in records
            if r.get("input_hash") == input_hash
            and r.get("status") == "completed"
        ]
        if not matching:
            return None
        matching.sort(key=lambda r: r.get("completed_at", ""), reverse=True)
        job = matching[0]
        return {
            "job_id": job.get("job_id"),
            "status": job.get("status"),
            "output_uri": job.get("output_uri"),
            "frames_rendered": job.get("frames_completed"),
            "input_hash": job.get("input_hash"),
        }

    async def update_status(
        self,
        job_id: UUID,
        status: str,        error_message: Optional[str] = None,
        error_code: Optional[str] = None,
    ) -> Optional[dict[str, Any]]:
        """Update render job status."""
        updates = {"status": status}
        if error_message:
            updates["error_message"] = error_message
        if error_code:
            updates["error_code"] = error_code

        now = __import__("datetime").datetime.now().isoformat()
        if status == "running" and not await self._get_field(job_id, "started_at"):
            updates["started_at"] = now
        if status in ("completed", "failed", "cancelled"):
            updates["completed_at"] = now

        return _store.update(self.TABLE, str(job_id), updates)

    async def update_output_uri(self, job_id: UUID, output_uri: str) -> Optional[dict[str, Any]]:
        """Persist the final render output location."""
        return _store.update(self.TABLE, str(job_id), {"output_uri": output_uri})

    async def _get_field(self, job_id: UUID, field: str) -> Optional[str]:
        record = _store.get(self.TABLE, str(job_id))
        return record.get(field) if record else None

    async def increment_progress(
        self,
        job_id: UUID,
        frames_completed: int,
    ) -> Optional[dict[str, Any]]:
        """Increment render progress."""
        return _store.update(self.TABLE, str(job_id), {"frames_completed": frames_completed})

    async def cancel(self, job_id: UUID) -> bool:
        """Cancel a render job."""
        record = _store.get(self.TABLE, str(job_id))
        if not record:
            return False
        if record.get("status") in ("completed", "failed", "cancelled"):
            return False
        _store.update(self.TABLE, str(job_id), {
            "status": "cancelled",
            "completed_at": __import__("datetime").datetime.now().isoformat(),
        })
        return True


__all__ = ["RenderJobRepository"]