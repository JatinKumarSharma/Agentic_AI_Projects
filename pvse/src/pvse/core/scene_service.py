"""Scene service - business logic for scene management and VSDL validation."""

from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

from pvse.domain.vsdl.validator import VsdlValidator
from pvse.storage.repositories.scene_repository import SceneRepository
from pvse.storage.repositories.shot_repository import ShotRepository


class SceneService:
    """Service layer for scene operations."""

    def __init__(
        self,
        scene_repository: SceneRepository,
        shot_repository: ShotRepository,
        vsdl_validator: VsdlValidator,
    ):
        self._scenes = scene_repository
        self._shots = shot_repository
        self._validator = vsdl_validator

    async def create_scene(
        self,
        sequence_id: UUID,
        title: str,
        duration_frames: int,
        frame_rate: int,
        canvas_width: int,
        canvas_height: int,
        vsdl_document: dict[str, Any],
        background_color: str = "#000000",
    ) -> Tuple[dict[str, Any], List[str]]:
        """Create a new scene with VSDL validation.

        Returns (scene_dict, validation_errors).
        """
        # Validate VSDL
        is_valid, errors = self._validator.validate(vsdl_document)

        scene = await self._scenes.create({
            "sequence_id": str(sequence_id),
            "title": title,
            "duration_frames": duration_frames,
            "frame_rate": frame_rate,
            "canvas_width": canvas_width,
            "canvas_height": canvas_height,
            "background_color": background_color,
            "status": "draft",
            "vsdl_document": vsdl_document,
            "vsdl_version": "1.0.0",
            "validation_errors": errors,
        })

        return {
            "scene_id": str(scene["scene_id"]),
            "sequence_id": str(scene["sequence_id"]),
            "title": scene["title"],
            "status": scene["status"],
            "vsdl_version": scene["vsdl_version"],
            "validation_errors": scene["validation_errors"],
            "created_at": scene["created_at"],
        }, errors

    async def get_scene(self, scene_id: UUID) -> Optional[dict[str, Any]]:
        """Get a scene by ID."""
        scene = await self._scenes.get_by_id(scene_id)
        if not scene:
            return None
        shots = await self._shots.list_by_scene(scene_id)
        return {
            "scene_id": str(scene["scene_id"]),
            "sequence_id": str(scene["sequence_id"]),
            "title": scene.get("title"),
            "duration_frames": scene["duration_frames"],
            "frame_rate": scene["frame_rate"],
            "canvas_width": scene["canvas_width"],
            "canvas_height": scene["canvas_height"],
            "status": scene["status"],
            "vsdl_document": scene["vsdl_document"],
            "vsdl_version": scene["vsdl_version"],
            "validation_errors": scene.get("validation_errors", []),
            "shots": [
                {
                    "shot_id": str(s["shot_id"]),
                    "shot_index": s["shot_index"],
                    "start_frame": s["start_frame"],
                    "end_frame": s["end_frame"],
                }
                for s in shots
            ],
            "created_at": scene["created_at"],
        }

    async def validate_vsdl(self, vsdl_document: dict[str, Any]) -> Tuple[bool, List[str]]:
        """Validate a VSDL document without writing."""
        return self._validator.validate(vsdl_document)

    async def update_scene_vsdl(
        self,
        scene_id: UUID,
        vsdl_document: dict[str, Any],
    ) -> Tuple[dict[str, Any], List[str]]:
        """Update scene VSDL document with re-validation."""
        is_valid, errors = self._validator.validate(vsdl_document)

        scene = await self._scenes.update_vsdl(scene_id, vsdl_document, errors)
        if not scene:
            raise ValueError(f"Scene {scene_id} not found")

        return {
            "scene_id": str(scene["scene_id"]),
            "status": scene["status"],
            "validation_errors": scene.get("validation_errors", []),
            "updated_at": scene["updated_at"],
        }, errors


__all__ = ["SceneService"]