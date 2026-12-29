"""Pydantic v2 models generated from VSDL JSON Schema.

These models provide type-safe representations of VSDL documents
and are used for validation before compilation.
"""

from typing import Any, List, Optional, Union
from uuid import UUID

from pydantic import BaseModel, Field, ValidationInfo, field_validator


class NormalizedPoint(BaseModel):
    """A point in normalized 2D coordinates [0, 1] x [0, 1]."""

    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)


class Transform2D(BaseModel):
    """2D transform with position, rotation, scale, and anchor."""

    position: Optional[NormalizedPoint] = None
    rotation: float = 0.0
    scale: dict[str, Any] = Field(default_factory=lambda: {"x": 1.0, "y": 1.0})
    anchor: Optional[NormalizedPoint] = None


class AssetRef(BaseModel):
    """Immutable reference to an asset version."""

    asset_id: UUID
    version: str = Field(pattern=r"^v\d+\.\d+\.\d+$")
    transform: Optional[Transform2D] = None
    z_index: int = 0
    opacity: float = Field(default=1.0, ge=0, le=1)
    blend_mode: str = "normal"
    mask: Optional["AssetRef"] = None


class Layer(BaseModel):
    """Environment layer definition."""

    layer_id: str = Field(min_length=1)
    asset_ref: AssetRef
    z_index: int = 0
    visible: bool = True


class CameraMovement(BaseModel):
    """Camera movement definition with keyframes."""

    type: str
    target_layer_id: Optional[str] = None
    keyframes: List[dict[str, Any]]
    constraints: List[dict[str, Any]] = Field(default_factory=list)


class Camera(BaseModel):
    """Camera definition for a shot."""

    type: str
    transform: Optional[Transform2D] = None
    movement: Optional[CameraMovement] = None
    field_of_view: float = 60.0
    near_clip: float = 0.1
    far_clip: float = 1000.0


class AnimationTrack(BaseModel):
    """Animation track for a layer property."""

    property: str
    keyframes: List[dict[str, Any]]
    loop: bool = False
    loop_start_frame: int = 0


class LayerInstance(BaseModel):
    """Layer instance within a shot."""

    layer_id: str = Field(min_length=1)
    asset_ref: AssetRef
    animations: List[AnimationTrack] = Field(default_factory=list)
    opacity: float = Field(default=1.0, ge=0, le=1)
    blend_mode: str = "normal"
    mask: Optional[AssetRef] = None
    visible: bool = True
    clipping: bool = False


class Shot(BaseModel):
    """A camera composition within a scene."""

    shot_id: UUID
    start_frame: int = Field(ge=0)
    end_frame: int = Field(ge=1)
    camera: Camera
    layers: List[LayerInstance] = Field(min_length=1)
    audio_overrides: List[dict[str, Any]] = Field(default_factory=list)

    @field_validator("end_frame")
    @classmethod
    def end_after_start(cls, v: int, info: ValidationInfo) -> int:
        if info.data and "start_frame" in info.data and v <= info.data["start_frame"]:
            raise ValueError("end_frame must be greater than start_frame")
        return v


class AudioCue(BaseModel):
    """Audio cue definition."""

    asset_id: UUID
    start_frame: int = Field(ge=0)
    duration_frames: int = Field(ge=1)
    volume: float = Field(default=1.0, ge=0, le=2)
    fade_in_frames: int = 0
    fade_out_frames: int = 0
    pan: float = Field(default=0, ge=-1, le=1)
    loop: bool = False


class Constraint(BaseModel):
    """Scene constraint definition."""

    type: str
    source_layer_id: Optional[str] = None
    target_layer_id: Optional[str] = None
    parameters: dict[str, Any] = Field(default_factory=dict)
    enabled: bool = True


class Canvas(BaseModel):
    """Canvas configuration."""

    width: int = Field(ge=1, le=7680)
    height: int = Field(ge=1, le=4320)
    frame_rate: int
    background_color: str = "#000000"
    pixel_aspect_ratio: float = Field(default=1.0, ge=0.1, le=10.0)


class Environment(BaseModel):
    """Environment definition."""

    asset_ref: Optional[AssetRef] = None
    layers: List[Layer] = Field(default_factory=list)


class VsdlScene(BaseModel):
    """Top-level VSDL scene document."""

    schema_version: str = "1.0.0"
    project_id: UUID
    sequence_id: Optional[UUID] = None
    scene_id: UUID
    canvas: Canvas
    duration_frames: Optional[int] = Field(default=None, ge=1)
    environment: Optional[Environment] = None
    shots: List[Shot] = Field(min_length=1)
    audio_cues: List[AudioCue] = Field(default_factory=list)
    constraints: List[Constraint] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


__all__ = [
    "NormalizedPoint",
    "Transform2D",
    "AssetRef",
    "Layer",
    "CameraMovement",
    "Camera",
    "AnimationTrack",
    "LayerInstance",
    "Shot",
    "AudioCue",
    "Constraint",
    "Canvas",
    "Environment",
    "VsdlScene",
]