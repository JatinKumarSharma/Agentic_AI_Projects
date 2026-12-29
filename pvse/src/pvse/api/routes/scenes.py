"""Scene API routes."""

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from pvse.api.deps import get_scene_service, get_sequence_repository
from pvse.core.scene_service import SceneService
from pvse.storage.repositories.sequence_repository import SequenceRepository

router = APIRouter()


class SceneCreate(BaseModel):
    sequence_id: UUID
    title: str
    duration_frames: int
    frame_rate: int
    canvas_width: int
    canvas_height: int
    background_color: str = "#000000"
    vsdl_document: dict[str, Any]


class SceneResponse(BaseModel):
    scene_id: str
    sequence_id: str
    title: str
    status: str
    vsdl_version: str


@router.post("", response_model=SceneResponse, status_code=status.HTTP_201_CREATED)
async def create_scene(
    scene: SceneCreate,
    sequences: SequenceRepository = Depends(get_sequence_repository),
    service: SceneService = Depends(get_scene_service),
) -> Any:
    """Create a new scene."""
    if await sequences.get_by_id(scene.sequence_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sequence not found")
    _valid, errors = await service.validate_vsdl(scene.vsdl_document)
    if errors:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": "VSDL validation failed", "errors": errors},
        )
    created, _errors = await service.create_scene(
        sequence_id=scene.sequence_id,
        title=scene.title,
        duration_frames=scene.duration_frames,
        frame_rate=scene.frame_rate,
        canvas_width=scene.canvas_width,
        canvas_height=scene.canvas_height,
        background_color=scene.background_color,
        vsdl_document=scene.vsdl_document,
    )
    return created


@router.get("/{scene_id}", response_model=SceneResponse)
async def get_scene(
    scene_id: UUID,
    service: SceneService = Depends(get_scene_service),
) -> Any:
    """Get a scene by ID."""
    scene = await service.get_scene(scene_id)
    if scene is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scene not found")
    return scene


@router.post("/{scene_id}/validate")
async def validate_scene_vsdl(
    scene_id: UUID,
    vsdl_document: dict[str, Any],
    service: SceneService = Depends(get_scene_service),
) -> Any:
    """Validate a VSDL document and store it on the scene."""
    if await service.get_scene(scene_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scene not found")
    updated, errors = await service.update_scene_vsdl(scene_id, vsdl_document)
    return {
        "scene_id": str(scene_id),
        "valid": not errors,
        "errors": errors,
        "status": updated.get("status"),
        "updated_at": updated.get("updated_at"),
    }


__all__ = ["router"]
