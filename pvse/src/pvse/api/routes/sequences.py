"""Sequence API routes."""

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from pvse.api.deps import get_project_repository, get_sequence_repository
from pvse.storage.repositories.project_repository import ProjectRepository
from pvse.storage.repositories.sequence_repository import SequenceRepository

router = APIRouter()


class SequenceCreate(BaseModel):
    project_id: UUID
    title: str
    ordering: int = 0


class SequenceResponse(BaseModel):
    sequence_id: str
    project_id: str
    title: str
    ordering: int
    status: str


@router.post("", response_model=SequenceResponse, status_code=status.HTTP_201_CREATED)
async def create_sequence(
    sequence: SequenceCreate,
    projects: ProjectRepository = Depends(get_project_repository),
    repository: SequenceRepository = Depends(get_sequence_repository),
) -> Any:
    """Create a new sequence."""
    if await projects.get_by_id(sequence.project_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return await repository.create(
        {
            "project_id": str(sequence.project_id),
            "title": sequence.title,
            "ordering": sequence.ordering,
            "status": "draft",
        }
    )


@router.get("/{sequence_id}", response_model=SequenceResponse)
async def get_sequence(
    sequence_id: UUID,
    repository: SequenceRepository = Depends(get_sequence_repository),
) -> Any:
    """Get a sequence by ID."""
    sequence = await repository.get_by_id(sequence_id)
    if sequence is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sequence not found")
    return sequence


__all__ = ["router"]
