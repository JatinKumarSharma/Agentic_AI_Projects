"""Asset API routes."""

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from pvse.api.deps import get_asset_service, get_project_repository
from pvse.core.asset_service import AssetService
from pvse.storage.repositories.project_repository import ProjectRepository

router = APIRouter()


class AssetCreate(BaseModel):
    project_id: UUID
    type: str
    name: str
    description: str = ""


class AssetResponse(BaseModel):
    asset_id: str
    project_id: str
    type: str
    name: str
    status: str


@router.post("", response_model=AssetResponse, status_code=status.HTTP_201_CREATED)
async def create_asset(
    asset: AssetCreate,
    projects: ProjectRepository = Depends(get_project_repository),
    service: AssetService = Depends(get_asset_service),
) -> Any:
    """Create a new asset."""
    if await projects.get_by_id(asset.project_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return await service.create_asset(
        project_id=asset.project_id,
        asset_type=asset.type,
        name=asset.name,
        description=asset.description or None,
    )


@router.get("/{asset_id}", response_model=AssetResponse)
async def get_asset(
    asset_id: UUID,
    service: AssetService = Depends(get_asset_service),
) -> Any:
    """Get an asset by ID."""
    asset = await service.get_asset(asset_id)
    if asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")
    return asset


__all__ = ["router"]
