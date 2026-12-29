"""Shot repository - CRUD operations for shots using in-memory store."""

from typing import Any, Dict, List, Optional
from uuid import UUID

from pvse.storage.db import _store


class ShotRepository:
    """Repository for shot CRUD operations using in-memory store."""

    TABLE = "shots"

    async def create(self, shot_data: Dict[str, Any]) -> dict[str, Any]:
        """Create a new shot."""
        return _store.create(self.TABLE, shot_data)

    async def list_by_scene(
        self,
        scene_id: UUID,
        ordering: bool = True,
    ) -> List[dict[str, Any]]:
        """List shots by scene, ordered by shot_index."""
        records = _store.list(self.TABLE)
        filtered = [
            r for r in records
            if r.get("scene_id") == str(scene_id)
        ]
        if ordering:
            filtered.sort(key=lambda r: r.get("shot_index", 0))
        return filtered

    async def update(self, shot_id: UUID, updates: Dict[str, Any]) -> Optional[dict[str, Any]]:
        """Update shot fields."""
        return _store.update(self.TABLE, str(shot_id), updates)

    async def delete(self, shot_id: UUID) -> bool:
        """Delete a shot."""
        return _store.delete(self.TABLE, str(shot_id))

    async def get_by_id(self, shot_id: UUID) -> Optional[dict[str, Any]]:
        """Get a shot by ID."""
        return _store.get(self.TABLE, str(shot_id))


__all__ = ["ShotRepository"]