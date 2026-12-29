"""Generated Pydantic models from VSDL Schema."""

from datetime import datetime
from typing import Any, Dict, List, Optional, Union
from uuid import UUID
from pydantic import BaseModel, Field, validator
from enum import Enum

class Assetref(BaseModel):
    asset_id: UUID = Field()
    version: str = Field()
    transform: Optional[str] = None = Field()
    z_index: Optional[int] = None = Field(default=0)
    opacity: Optional[float] = None = Field(default=1)
    blend_mode: Optional[str] = None = Field(default="normal")
    mask: Optional[str] = None = Field()

    @validator('blend_mode')
    def validate_blend_mode(cls, v):
        if v not in ['normal', 'multiply', 'screen', 'overlay', 'darken', 'lighten']:
            raise ValueError(f"{v} not in ['normal', 'multiply', 'screen', 'overlay', 'darken', 'lighten']")
        return v

class Transform2d(BaseModel):
    position: Optional[str] = None = Field()
    rotation: Optional[float] = None = Field(default=0)
    scale: Optional[Dict[str, Any]] = None = Field()
    anchor: Optional[str] = None = Field()

class Normalizedpoint(BaseModel):
    x: float = Field()
    y: float = Field()

class Shot(BaseModel):
    shot_id: UUID = Field()
    start_frame: int = Field()
    end_frame: int = Field()
    camera: str = Field()
    layers: List[str] = Field()
    audio_overrides: Optional[List[str]] = None = Field()

class Camera(BaseModel):
    type: str = Field()
    transform: Optional[str] = None = Field()
    movement: Optional[str] = None = Field()
    field_of_view: Optional[float] = None = Field(default=60)
    near_clip: Optional[float] = None = Field(default=0.1)
    far_clip: Optional[float] = None = Field(default=1000.0)

    @validator('type')
    def validate_type(cls, v):
        if v not in ['orthographic', 'perspective']:
            raise ValueError(f"{v} not in ['orthographic', 'perspective']")
        return v

class Cameramovement(BaseModel):
    type: Optional[str] = None = Field()
    target_layer_id: Optional[str] = None = Field()
    keyframes: Optional[List[Dict[str, Any]]] = None = Field()
    constraints: Optional[List[str]] = None = Field()

    @validator('type')
    def validate_type(cls, v):
        if v not in ['static', 'pan', 'zoom', 'push_in', 'pull_out', 'orbit', 'track', 'shake']:
            raise ValueError(f"{v} not in ['static', 'pan', 'zoom', 'push_in', 'pull_out', 'orbit', 'track', 'shake']")
        return v

class Cameraconstraint(BaseModel):
    type: str = Field()
    target_layer_id: Optional[str] = None = Field()
    parameters: Optional[Dict[str, Any]] = None = Field()

    @validator('type')
    def validate_type(cls, v):
        if v not in ['keep_in_frame', 'bounds', 'follow', 'lead', 'lock_offset']:
            raise ValueError(f"{v} not in ['keep_in_frame', 'bounds', 'follow', 'lead', 'lock_offset']")
        return v

class Layerinstance(BaseModel):
    layer_id: str = Field()
    asset_ref: str = Field()
    animations: Optional[List[str]] = None = Field(default=[])
    opacity: Optional[float] = None = Field(default=1)
    blend_mode: Optional[str] = None = Field(default="normal")
    mask: Optional[str] = None = Field()
    visible: Optional[bool] = None = Field(default=true)
    clipping: Optional[bool] = None = Field(default=false)

    @validator('blend_mode')
    def validate_blend_mode(cls, v):
        if v not in ['normal', 'multiply', 'screen', 'overlay', 'darken', 'lighten']:
            raise ValueError(f"{v} not in ['normal', 'multiply', 'screen', 'overlay', 'darken', 'lighten']")
        return v

class Animationtrack(BaseModel):
    property: str = Field()
    keyframes: List[Dict[str, Any]] = Field()
    loop: Optional[bool] = None = Field(default=false)
    loop_start_frame: Optional[int] = None = Field(default=0)

    @validator('property')
    def validate_property(cls, v):
        if v not in ['transform.position.x', 'transform.position.y', 'transform.rotation', 'transform.scale.x', 'transform.scale.y', 'transform.anchor.x', 'transform.anchor.y', 'opacity', 'camera.zoom', 'camera.position.x', 'camera.position.y', 'camera.rotation', 'field_of_view']:
            raise ValueError(f"{v} not in ['transform.position.x', 'transform.position.y', 'transform.rotation', 'transform.scale.x', 'transform.scale.y', 'transform.anchor.x', 'transform.anchor.y', 'opacity', 'camera.zoom', 'camera.position.x', 'camera.position.y', 'camera.rotation', 'field_of_view']")
        return v

class Audiocue(BaseModel):
    asset_id: UUID = Field()
    start_frame: int = Field()
    duration_frames: Optional[int] = None = Field()
    volume: Optional[float] = None = Field(default=1.0)
    fade_in_frames: Optional[int] = None = Field(default=0)
    fade_out_frames: Optional[int] = None = Field(default=0)
    pan: Optional[float] = None = Field(default=0)
    loop: Optional[bool] = None = Field(default=false)

class Constraint(BaseModel):
    type: str = Field()
    source_layer_id: Optional[str] = None = Field()
    target_layer_id: Optional[str] = None = Field()
    parameters: Optional[Dict[str, Any]] = None = Field()
    enabled: Optional[bool] = None = Field(default=true)

    @validator('type')
    def validate_type(cls, v):
        if v not in ['attach', 'face', 'ground', 'within_bounds', 'no_overlap', 'z_order']:
            raise ValueError(f"{v} not in ['attach', 'face', 'ground', 'within_bounds', 'no_overlap', 'z_order']")
        return v

class Easing(BaseModel):

class Layer(BaseModel):
    layer_id: str = Field()
    asset_ref: str = Field()
    z_index: Optional[int] = None = Field(default=0)
    visible: Optional[bool] = None = Field(default=true)
