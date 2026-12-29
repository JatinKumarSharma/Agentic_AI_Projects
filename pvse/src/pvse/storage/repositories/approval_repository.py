"""Approval repository - CRUD operations for approvals using in-memory store."""

from typing import Any, Dict, List, Optional
from uuid import UUID

from pvse.storage.db import _store


class ApprovalRepository:
    """Repository for approval CRUD operations using in-memory store."""

    TABLE = "approvals"

    async def create(self, approval_data: Dict[str, Any]) -> dict[str, Any]:
        """Create a new approval request."""
        record = _store.create(self.TABLE, approval_data)
        record.setdefault("requested_at", record["created_at"])
        return record

    async def get_by_id(self, approval_id: UUID) -> Optional[dict[str, Any]]:
        """Get an approval by ID."""
        return _store.get(self.TABLE, str(approval_id))

    async def list_by_object(
        self,
        object_type: str,
        object_id: UUID,
    ) -> List[dict[str, Any]]:
        """List approvals for a specific object."""
        records = _store.list(self.TABLE)
        return [
            r for r in records
            if r.get("object_type") == object_type
            and r.get("object_id") == str(object_id)
        ]

    async def get_latest_by_object(
        self,
        object_type: str,
        object_id: UUID,
    ) -> Optional[dict[str, Any]]:
        """Get the latest approval for an object."""
        records = await self.list_by_object(object_type, object_id)
        if not records:
            return None
        records.sort(key=lambda r: r.get("requested_at", ""), reverse=True)
        return records[0]

    async def decide(
        self,
        approval_id: UUID,
        decision: str,
        decided_by: UUID,
        comments: Optional[str] = None,
    ) -> Optional[dict[str, Any]]:
        """Decide an approval (approve/reject/changes_requested)."""
        now = __import__("datetime").datetime.now().isoformat()
        updates = {
            "decision": decision,
            "decided_by": str(decided_by),
            "decided_at": now,
        }
        if comments is not None:
            updates["comments"] = comments
        return _store.update(self.TABLE, str(approval_id), updates)


__all__ = ["ApprovalRepository"]