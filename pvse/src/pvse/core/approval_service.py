"""Approval service - business logic for approval workflow."""

from typing import Any, Dict, List, Optional
from uuid import UUID

from pvse.storage.repositories.approval_repository import ApprovalRepository


class ApprovalService:
    """Service layer for approval operations."""

    def __init__(self, approval_repository: ApprovalRepository):
        self._repo = approval_repository

    async def request_approval(
        self,
        project_id: UUID,
        object_type: str,
        object_id: UUID,
        object_version: Optional[str],
        requested_by: UUID,
    ) -> dict[str, Any]:
        """Request an approval for an object."""
        approval = await self._repo.create({
            "project_id": str(project_id),
            "object_type": object_type,
            "object_id": str(object_id),
            "object_version": object_version,
            "decision": "pending",
            "requested_by": str(requested_by),
        })
        return {
            "approval_id": str(approval["approval_id"]),
            "object_type": approval["object_type"],
            "object_id": str(approval["object_id"]),
            "decision": approval["decision"],
            "requested_at": approval["requested_at"],
        }

    async def decide_approval(
        self,
        approval_id: UUID,
        decision: str,
        decided_by: UUID,
        comments: Optional[str] = None,
    ) -> dict[str, Any]:
        """Decide an approval."""
        approval = await self._repo.decide(
            approval_id=approval_id,
            decision=decision,
            decided_by=decided_by,
            comments=comments,
        )
        if not approval:
            raise ValueError(f"Approval {approval_id} not found")
        return {
            "approval_id": str(approval["approval_id"]),
            "object_type": approval.get("object_type", ""),
            "object_id": str(approval.get("object_id", "")),
            "decision": approval["decision"],
            "requested_at": approval.get("requested_at") or approval.get("created_at", ""),
            "decided_by": str(approval["decided_by"]),
            "decided_at": approval.get("decided_at"),
        }

    async def get_pending_approvals(self, project_id: UUID) -> List[dict[str, Any]]:
        """Get all pending approvals for a project."""
        approvals = await self._repo.list_by_object("project", project_id)
        return [
            {
                "approval_id": str(a["approval_id"]),
                "object_type": a["object_type"],
                "object_id": str(a["object_id"]),
                "decision": a["decision"],
                "requested_at": a["requested_at"],
            }
            for a in approvals
            if a.get("decision") == "pending"
        ]


__all__ = ["ApprovalService"]