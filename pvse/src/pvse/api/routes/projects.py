"""Project API routes."""

from typing import Any, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from pvse.api.deps import LOCAL_OWNER_ID, get_project_service
from pvse.core.project_service import ProjectService

router = APIRouter()

_UPDATABLE_FIELDS = {"name", "slug", "description", "settings"}


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    slug: str = Field(min_length=1, max_length=255, pattern=r"^[a-z0-9-]+$")
    description: str = ""
    settings: dict[str, Any] = {}
    owner_id: Optional[UUID] = None


class ProjectResponse(BaseModel):
    project_id: str
    name: str
    slug: str
    description: str
    owner_id: str
    status: str
    settings: dict[str, Any]
    created_at: str
    updated_at: str


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_project(
    project: ProjectCreate,
    service: ProjectService = Depends(get_project_service),
) -> Any:
    """Create a new project."""
    try:
        return await service.create_project(
            name=project.name,
            slug=project.slug,
            owner_id=project.owner_id or LOCAL_OWNER_ID,
            description=project.description,
            settings=project.settings,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: UUID,
    service: ProjectService = Depends(get_project_service),
) -> Any:
    """Get a project by ID."""
    project = await service.get_project(project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return project


@router.patch("/{project_id}", response_model=ProjectResponse)
async def update_project(
    project_id: UUID,
    updates: dict[str, Any],
    service: ProjectService = Depends(get_project_service),
) -> Any:
    """Update project settings."""
    allowed = {key: value for key, value in updates.items() if key in _UPDATABLE_FIELDS}
    if not allowed:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No updatable fields supplied")
    updated = await service.update_project(project_id, allowed)
    if updated is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return await service.get_project(project_id)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def archive_project(
    project_id: UUID,
    service: ProjectService = Depends(get_project_service),
) -> None:
    """Archive a project."""
    if not await service.archive_project(project_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")


@router.get("")
async def list_projects(
    owner_id: Optional[UUID] = None,
    project_status: Optional[str] = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    service: ProjectService = Depends(get_project_service),
) -> Any:
    """List projects."""
    return await service.list_projects(owner_id or LOCAL_OWNER_ID, project_status, limit, offset)


__all__ = ["router"]
