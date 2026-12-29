"""Render job API routes."""

from typing import Any, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from pvse.api.deps import (
    get_content_cache,
    get_render_service,
    get_scene_repository,
    get_sequence_repository,
)
from pvse.core.render_service import RenderService
from pvse.domain.cache.content_cache import ContentCache
from pvse.storage.repositories.scene_repository import SceneRepository
from pvse.storage.repositories.sequence_repository import SequenceRepository

router = APIRouter()


class RenderRequest(BaseModel):
    renderer_id: str = "remotion"
    profile_name: str = "preview"
    priority: int = 0


class RenderResponse(BaseModel):
    job_id: str
    status: str
    input_hash: str
    cached: bool


@router.post("/{scene_id}", response_model=RenderResponse, status_code=status.HTTP_202_ACCEPTED)
async def queue_render(
    scene_id: UUID,
    request: RenderRequest,
    scenes: SceneRepository = Depends(get_scene_repository),
    sequences: SequenceRepository = Depends(get_sequence_repository),
    cache: ContentCache = Depends(get_content_cache),
    service: RenderService = Depends(get_render_service),
) -> Any:
    """Queue a scene for rendering."""
    scene = await scenes.get_by_id(scene_id)
    if scene is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scene not found")
    sequence = await sequences.get_by_id(UUID(str(scene["sequence_id"])))
    if sequence is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sequence not found")
    input_hash = cache.compute_key(
        scene.get("vsdl_document") or {},
        "",
        request.renderer_id,
        "1",
        request.profile_name,
    )
    try:
        result = await service.submit_render(
            project_id=UUID(str(sequence["project_id"])),
            scene_id=scene_id,
            renderer_id=request.renderer_id,
            profile_name=request.profile_name,
            priority=request.priority,
            input_hash=input_hash,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return result


@router.get("/{job_id}")
async def get_render_status(
    job_id: UUID,
    service: RenderService = Depends(get_render_service),
) -> Any:
    """Get render job status."""
    job = await service.get_render_status(job_id)
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Render job not found")
    return job


@router.post("/{job_id}/cancel")
async def cancel_render(
    job_id: UUID,
    service: RenderService = Depends(get_render_service),
) -> Any:
    """Cancel a render job."""
    job = await service.get_render_status(job_id)
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Render job not found")
    if job.get("status") in ("completed", "failed", "cancelled"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Render job is already {job.get('status')}",
        )
    cancelled = await service.cancel_render(job_id)
    if not cancelled:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Render job could not be cancelled")
    return {"job_id": str(job_id), "status": "cancelled"}


__all__ = ["router"]
