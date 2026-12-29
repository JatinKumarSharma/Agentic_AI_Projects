"""Storyboard Plan repository - CRUD operations for Storyboard Plans using in-memory store."""

from typing import Any, Dict, Optional
from uuid import UUID

from pvse.storage.db import _store


class StoryboardPlanRepository:
    """Repository for Storyboard Plan CRUD operations using in-memory store."""

    TABLE = "storyboard_plans"

    async def create(self, plan_data: Dict[str, Any]) -> dict[str, Any]:
        """Create a new Storyboard Plan."""
        return _store.create(self.TABLE, plan_data)

    async def get_by_id(self, plan_id: UUID) -> Optional[dict[str, Any]]:
        """Get a Storyboard Plan by ID."""
        return _store.get(self.TABLE, str(plan_id))

    async def get_by_project(self, project_id: UUID) -> Optional[dict[str, Any]]:
        """Get the Storyboard Plan for a project."""
        records = _store.list(self.TABLE)
        for record in records:
            if record.get("project_id") == str(project_id):
                return record
        return None

    async def update(self, plan_id: UUID, updates: Dict[str, Any]) -> Optional[dict[str, Any]]:
        """Update Storyboard Plan fields."""
        return _store.update(self.TABLE, str(plan_id), updates)


__all__ = ["StoryboardPlanRepository"]
