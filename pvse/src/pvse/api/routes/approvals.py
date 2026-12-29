"""Approval API routes."""

from typing import Any, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from pvse.api.deps import get_approval_service
from pvse.core.approval_service import ApprovalService

router = APIRouter()

_VALID_DECISIONS = {"approved", "rejected", "changes_requested"}


class ApprovalCreate(BaseModel):
    project_id: UUID
    object_type: str
    object_id: UUID
    object_version: Optional[str] = None
    requested_by: UUID


class ApprovalResponse(BaseModel):
    approval_id: str
    object_type: str
    object_id: str
    decision: str
    requested_at: str


@router.post("", response_model=ApprovalResponse, status_code=status.HTTP_201_CREATED)
async def request_approval(
    approval: ApprovalCreate,
    service: ApprovalService = Depends(get_approval_service),
) -> Any:
    """Request an approval."""
    return await service.request_approval(
        project_id=approval.project_id,
        object_type=approval.object_type,
        object_id=approval.object_id,
        object_version=approval.object_version,
        requested_by=approval.requested_by,
    )


@router.post("/{approval_id}/decide", response_model=ApprovalResponse)
async def decide_approval(
    approval_id: UUID,
    decision: str,
    decided_by: UUID,
    comments: Optional[str] = None,
    service: ApprovalService = Depends(get_approval_service),
) -> Any:
    """Decide an approval."""
    if decision not in _VALID_DECISIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"decision must be one of {sorted(_VALID_DECISIONS)}",
        )
    try:
        return await service.decide_approval(
            approval_id=approval_id,
            decision=decision,
            decided_by=decided_by,
            comments=comments,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


__all__ = ["router"]
