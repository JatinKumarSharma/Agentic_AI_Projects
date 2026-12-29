"""Project repository - CRUD operations for projects using in-memory store."""

from typing import Any, Dict, List, Optional
from uuid import UUID

from pvse.storage.db import _store


class ProjectRepository:
    """Repository for project CRUD operations using in-memory store."""

    TABLE = "projects"

    async def create(self, project_data: Dict[str, Any]) -> dict[str, Any]:
        """Create a new project."""
        return _store.create(self.TABLE, project_data)

    async def get_by_id(self, project_id: UUID) -> Optional[dict[str, Any]]:
        """Get a project by ID."""
        return _store.get(self.TABLE, str(project_id))

    async def get_by_slug(self, slug: str) -> Optional[dict[str, Any]]:
        """Get a project by slug."""
        for record in _store.list(self.TABLE):
            if record.get("slug") == slug:
                return record
        return None

    async def list_by_owner(
        self,
        owner_id: UUID,
        status: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> List[dict[str, Any]]:
        """List projects by owner with optional status filter."""
        records = _store.list(self.TABLE)
        filtered = [
            r for r in records
            if r.get("owner_id") == str(owner_id)
            and (status is None or r.get("status") == status)
        ]
        return filtered[offset:offset + limit]

    async def update(self, project_id: UUID, updates: Dict[str, Any]) -> Optional[dict[str, Any]]:
        """Update project fields."""
        return _store.update(self.TABLE, str(project_id), updates)

    async def archive(self, project_id: UUID) -> bool:
        """Soft delete a project by setting status to archived."""
        record = await self.get_by_id(project_id)
        if not record:
            return False
        record["status"] = "archived"
        record["deleted_at"] = __import__("datetime").datetime.now().isoformat()
        _store.update(self.TABLE, str(project_id), record)
        return True

    async def delete(self, project_id: UUID) -> bool:
        """Hard delete a project."""
        return _store.delete(self.TABLE, str(project_id))


__all__ = ["ProjectRepository"]