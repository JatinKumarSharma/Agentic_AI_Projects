"""Approval Request repository - CRUD operations for Approval Requests."""

from typing import Any, Dict, List, Optional
from uuid import UUID

from pvse.storage.db import _store


class ApprovalRequestRepository:
    """Repository for Approval Request CRUD operations."""

    TABLE = "approval_requests"

    async def create(self, request_data: Dict[str, Any]) -> dict[str, Any]:
        """Create a new approval request."""
        return _store.create(self.TABLE, request_data)

    async def get_by_id(self, request_id: UUID) -> Optional[dict[str, Any]]:
        """Get an approval request by ID."""
        return _store.get(self.TABLE, str(request_id))

    async def list_by_project(
        self,
        project_id: UUID,
        status_filter: Optional[str] = None,
    ) -> List[dict[str, Any]]:
        """List approval requests by project."""
        records = _store.list(self.TABLE)
        filtered = [
            r for r in records
            if r.get("project_id") == str(project_id)
            and (status_filter is None or r.get("status") == status_filter)
        ]
        return filtered

    async def list_pending_for_role(
        self,
        project_id: UUID,
        role: str,
    ) -> List[dict[str, Any]]:
        """List pending requests for a specific role (simplified)."""
        records = _store.list(self.TABLE)
        pending = [
            r for r in records
            if r.get("project_id") == str(project_id)
            and r.get("status") == "pending"
        ]
        return pending

    async def decide(
        self,
        request_id: UUID,
        decision: str,
        decided_by: UUID,
        notes: str = "",
    ) -> Optional[dict[str, Any]]:
        """Decide an approval request."""
        from datetime import datetime
        updates = {
            "status": decision,
            "decided_by": str(decided_by),
            "decided_at": datetime.now().isoformat(),
            "decision_notes": notes,
        }
        record = _store.get(self.TABLE, str(request_id))
        if not record:
            return None
        
        # Add to history
        history = record.get("history", [])
        history.append({
            "action": "decided",
            "decision": decision,
            "by": str(decided_by),
            "at": datetime.now().isoformat(),
            "notes": notes,
        })
        updates["history"] = history
        
        return _store.update(self.TABLE, str(request_id), updates)

    async def get_overdue(self, project_id: UUID) -> List[dict[str, Any]]:
        """Get overdue approval requests."""
        from datetime import datetime
        records = _store.list(self.TABLE)
        now = datetime.now()
        overdue = []
        for record in records:
            if (record.get("project_id") == str(project_id) and
                record.get("status") == "pending" and
                record.get("deadline") and
                datetime.fromisoformat(record["deadline"]) < now):
                overdue.append(record)
        return overdue


__all__ = ["ApprovalRequestRepository"]