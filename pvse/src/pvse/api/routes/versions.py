"""Asset version API routes."""

from typing import Any, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from pvse.api.deps import LOCAL_OWNER_ID, get_asset_service
from pvse.api.routes.files import FileCreate
from pvse.core.asset_service import AssetService

router = APIRouter()


class VersionCreate(BaseModel):
    version: str
    metadata: dict[str, Any] = {}
    files: list[FileCreate] = []


class VersionResponse(BaseModel):
    version_id: str
    asset_id: str
    version: str
    status: str


@router.post("/{asset_id}/versions", response_model=VersionResponse, status_code=status.HTTP_201_CREATED)
async def create_version(
    asset_id: UUID,
    version: VersionCreate,
    service: AssetService = Depends(get_asset_service),
) -> Any:
    """Create a new asset version."""
    asset = await service.get_asset(asset_id)
    if asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")
    if any(v.get("version") == version.version for v in asset.get("versions", [])):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Version {version.version} already exists",
        )
    try:
        return await service.create_asset_version(
            asset_id=asset_id,
            version=version.version,
            metadata=version.metadata,
            files=[f.model_dump() for f in version.files],
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/{asset_id}/versions/{version}/approve")
async def approve_version(
    asset_id: UUID,
    version: str,
    approved_by: Optional[UUID] = None,
    service: AssetService = Depends(get_asset_service),
) -> Any:
    """Approve an asset version."""
    asset = await service.get_asset(asset_id)
    if asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")
    record = next((v for v in asset.get("versions", []) if v.get("version") == version), None)
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Version not found")
    try:
        return await service.approve_asset_version(
            UUID(str(record["version_id"])),
            approved_by or LOCAL_OWNER_ID,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Version not found") from exc


__all__ = ["router"]
