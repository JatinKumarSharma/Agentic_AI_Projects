"""Scene Visual Plan repository - CRUD operations for Scene Visual Plans."""

from typing import Any, Dict, List, Optional
from uuid import UUID

from pvse.storage.db import _store


class SceneVisualPlanRepository:
    """Repository for Scene Visual Plan CRUD operations."""

    TABLE = "scene_visual_plans"

    async def create(self, plan_data: Dict[str, Any]) -> dict[str, Any]:
        """Create a new scene visual plan."""
        return _store.create(self.TABLE, plan_data)

    async def get_by_id(self, plan_id: UUID) -> Optional[dict[str, Any]]:
        """Get a plan by ID."""
        return _store.get(self.TABLE, str(plan_id))

    async def get_by_scene(self, scene_id: UUID) -> Optional[dict[str, Any]]:
        """Get plan by scene ID."""
        records = _store.list(self.TABLE)
        for record in records:
            if record.get("scene_id") == str(scene_id):
                return record
        return None

    async def list_by_project(
        self,
        project_id: UUID,
        status_filter: Optional[str] = None,
    ) -> List[dict[str, Any]]:
        """List plans by project with optional status filter."""
        records = _store.list(self.TABLE)
        filtered = [
            r for r in records
            if r.get("project_id") == str(project_id)
            and (status_filter is None or r.get("approval_status") == status_filter)
        ]
        return filtered

    async def update_status(self, plan_id: UUID, status: str) -> Optional[dict[str, Any]]:
        """Update plan approval status."""
        return _store.update(self.TABLE, str(plan_id), {
            "approval_status": status,
            "updated_at": __import__("datetime").datetime.now().isoformat(),
        })

    async def update(self, plan_id: UUID, updates: Dict[str, Any]) -> Optional[dict[str, Any]]:
        """Update plan fields."""
        return _store.update(self.TABLE, str(plan_id), updates)


__all__ = ["SceneVisualPlanRepository"]