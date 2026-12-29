"""Shot API routes."""

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from pvse.api.deps import get_scene_repository, get_shot_repository
from pvse.storage.repositories.scene_repository import SceneRepository
from pvse.storage.repositories.shot_repository import ShotRepository

router = APIRouter()


class ShotCreate(BaseModel):
    scene_id: UUID
    shot_index: int
    start_frame: int
    end_frame: int
    camera_config: dict[str, Any]
    layer_refs: list[Any]


class ShotResponse(BaseModel):
    shot_id: str
    scene_id: str
    shot_index: int
    start_frame: int
    end_frame: int


@router.post("", response_model=ShotResponse, status_code=status.HTTP_201_CREATED)
async def create_shot(
    shot: ShotCreate,
    scenes: SceneRepository = Depends(get_scene_repository),
    repository: ShotRepository = Depends(get_shot_repository),
) -> Any:
    """Create a new shot."""
    if await scenes.get_by_id(shot.scene_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scene not found")
    if shot.start_frame < 0 or shot.end_frame <= shot.start_frame:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Shot frame range must satisfy 0 <= start_frame < end_frame",
        )
    return await repository.create(
        {
            "scene_id": str(shot.scene_id),
            "shot_index": shot.shot_index,
            "start_frame": shot.start_frame,
            "end_frame": shot.end_frame,
            "duration_frames": shot.end_frame - shot.start_frame,
            "camera_config": shot.camera_config,
            "layer_refs": shot.layer_refs,
            "status": "draft",
        }
    )


__all__ = ["router"]
