"""Asset file API routes."""

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from pvse.api.deps import get_asset_file_repository, get_asset_service
from pvse.core.asset_service import AssetService
from pvse.storage.repositories.asset_file_repository import AssetFileRepository

router = APIRouter()


class FileCreate(BaseModel):
    storage_uri: str
    mime_type: str
    size_bytes: int
    checksum_sha256: str
    role: str


class FileResponse(BaseModel):
    file_id: str
    version_id: str
    storage_uri: str
    role: str


@router.post("/{asset_id}/versions/{version}/files", response_model=FileResponse, status_code=status.HTTP_201_CREATED)
async def add_file(
    asset_id: UUID,
    version: str,
    file: FileCreate,
    service: AssetService = Depends(get_asset_service),
    repository: AssetFileRepository = Depends(get_asset_file_repository),
) -> Any:
    """Add a file to an asset version."""
    asset = await service.get_asset(asset_id)
    if asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")
    record = next((v for v in asset.get("versions", []) if v.get("version") == version), None)
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Version not found")
    return await repository.create(
        {"version_id": str(record["version_id"]), **file.model_dump()}
    )


__all__ = ["router"]
