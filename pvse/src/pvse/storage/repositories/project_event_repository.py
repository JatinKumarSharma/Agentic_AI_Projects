"""Project event repository - CRUD operations for project events using in-memory store."""

from typing import Any, Dict, List, Optional
from uuid import UUID

from pvse.storage.db import _store


class ProjectEventRepository:
    """Repository for project event CRUD operations using in-memory store."""

    TABLE = "project_events"

    async def create(self, event_data: Dict[str, Any]) -> dict[str, Any]:
        """Create a new project event."""
        return _store.create(self.TABLE, event_data)

    async def list_by_project(
        self,
        project_id: UUID,
        limit: int = 100,
        offset: int = 0,
    ) -> List[dict[str, Any]]:
        """List events for a project, most recent first."""
        records = _store.list(self.TABLE)
        filtered = [r for r in records if r.get("project_id") == str(project_id)]
        filtered.sort(key=lambda r: r.get("created_at", ""), reverse=True)
        return filtered[offset:offset + limit]


__all__ = ["ProjectEventRepository"]