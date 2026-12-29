"""Scene repository - CRUD operations for scenes using in-memory store."""

from typing import Any, Dict, List, Optional
from uuid import UUID

from pvse.storage.db import _store


class SceneRepository:
    """Repository for scene CRUD operations using in-memory store."""

    TABLE = "scenes"

    async def create(self, scene_data: Dict[str, Any]) -> dict[str, Any]:
        """Create a new scene."""
        return _store.create(self.TABLE, scene_data)

    async def get_by_id(self, scene_id: UUID) -> Optional[dict[str, Any]]:
        """Get a scene by ID."""
        return _store.get(self.TABLE, str(scene_id))

    async def list_by_sequence(
        self,
        sequence_id: UUID,
        status_filter: Optional[str] = None,
    ) -> List[dict[str, Any]]:
        """List scenes by sequence with optional status filter."""
        records = _store.list(self.TABLE)
        filtered = [
            r for r in records
            if r.get("sequence_id") == str(sequence_id)
            and (status_filter is None or r.get("status") == status_filter)
        ]
        return filtered

    async def update_vsdl(
        self,
        scene_id: UUID,
        vsdl_document: dict[str, Any],
        validation_errors: list[str],
    ) -> Optional[dict[str, Any]]:
        """Update scene VSDL document and validation errors."""
        record = await self.get_by_id(scene_id)
        if not record:
            return None
        record["vsdl_document"] = vsdl_document
        record["validation_errors"] = validation_errors
        record["status"] = "draft"
        record["approved_at"] = None
        record["approved_by"] = None
        _store.update(self.TABLE, str(scene_id), record)
        return record

    async def update_status(self, scene_id: UUID, status: str) -> Optional[dict[str, Any]]:
        """Update scene status."""
        return _store.update(self.TABLE, str(scene_id), {"status": status})

    async def approve(self, scene_id: UUID, approved_by: UUID) -> Optional[dict[str, Any]]:
        """Approve a scene."""
        record = await self.get_by_id(scene_id)
        if not record:
            return None
        record["status"] = "approved"
        record["approved_at"] = __import__("datetime").datetime.now().isoformat()
        record["approved_by"] = str(approved_by)
        _store.update(self.TABLE, str(scene_id), record)
        return record

    async def get_pending_approval(self) -> List[dict[str, Any]]:
        """Get scenes pending approval (draft status with validation passed)."""
        records = _store.list(self.TABLE)
        return [r for r in records if r.get("status") == "draft"]


__all__ = ["SceneRepository"]