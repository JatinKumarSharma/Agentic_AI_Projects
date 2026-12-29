"""Sequence repository - CRUD operations for sequences using in-memory store."""

from typing import Any, Dict, List, Optional
from uuid import UUID

from pvse.storage.db import _store


class SequenceRepository:
    """Repository for sequence CRUD operations using in-memory store."""

    TABLE = "sequences"

    async def create(self, sequence_data: Dict[str, Any]) -> dict[str, Any]:
        """Create a new sequence."""
        return _store.create(self.TABLE, sequence_data)

    async def get_by_id(self, sequence_id: UUID) -> Optional[dict[str, Any]]:
        """Get a sequence by ID."""
        return _store.get(self.TABLE, str(sequence_id))

    async def list_by_project(
        self,
        project_id: UUID,
        ordering: bool = True,
    ) -> List[dict[str, Any]]:
        """List sequences by project, ordered by ordering field."""
        records = _store.list(self.TABLE)
        filtered = [
            r for r in records
            if r.get("project_id") == str(project_id)
        ]
        if ordering:
            filtered.sort(key=lambda r: r.get("ordering", 0))
        return filtered

    async def update(self, sequence_id: UUID, updates: Dict[str, Any]) -> Optional[dict[str, Any]]:
        """Update sequence fields."""
        return _store.update(self.TABLE, str(sequence_id), updates)

    async def delete(self, sequence_id: UUID) -> bool:
        """Delete a sequence."""
        return _store.delete(self.TABLE, str(sequence_id))


__all__ = ["SequenceRepository"]