"""Visual Bible repository - CRUD operations for Visual Bible using in-memory store."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pvse.storage.db import _store


class VisualBibleRepository:
    """Repository for Visual Bible CRUD operations using in-memory store."""

    TABLE = "visual_bibles"

    async def create(self, bible_data: Dict[str, Any]) -> dict[str, Any]:
        """Create a new Visual Bible."""
        return _store.create(self.TABLE, bible_data)

    async def get_by_id(self, bible_id: UUID) -> Optional[dict[str, Any]]:
        """Get a Visual Bible by ID."""
        return _store.get(self.TABLE, str(bible_id))

    async def get_by_project(self, project_id: UUID) -> Optional[dict[str, Any]]:
        """Get the Visual Bible for a project."""
        records = _store.list(self.TABLE)
        for record in records:
            if record.get("project_id") == str(project_id):
                return record
        return None

    async def update(self, bible_id: UUID, updates: Dict[str, Any]) -> Optional[dict[str, Any]]:
        """Update Visual Bible fields."""
        return _store.update(self.TABLE, str(bible_id), updates)

    async def approve(self, bible_id: UUID, approved_by: UUID) -> Optional[dict[str, Any]]:
        """Approve a Visual Bible."""
        from datetime import datetime
        updates = {
            "status": "approved",
            "approved_by": str(approved_by),
            "approved_at": datetime.now().isoformat(),
        }
        return _store.update(self.TABLE, str(bible_id), updates)

    async def add_change_log(self, bible_id: UUID, change: Dict[str, Any]) -> Optional[dict[str, Any]]:
        """Add an entry to the change log."""
        record = await self.get_by_id(bible_id)
        if not record:
            return None
        change_log = record.get("change_log", [])
        change["timestamp"] = datetime.now().isoformat()
        change_log.append(change)
        return _store.update(self.TABLE, str(bible_id), {"change_log": change_log})


__all__ = ["VisualBibleRepository"]