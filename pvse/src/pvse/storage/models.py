"""Data models for PVSE storage layer.

Phase 0: Simple Python dataclasses (no SQLAlchemy dependency).
Phase 1+: Replace with SQLAlchemy ORM models mapped to PostgreSQL tables.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional
import uuid


def generate_uuid() -> str:
    return str(uuid.uuid4())


@dataclass
class Project:
    project_id: str = field(default_factory=generate_uuid)
    name: str = ""
    slug: str = ""
    description: str = ""
    owner_id: str = ""
    status: str = "active"
    settings: dict[str, Any] = field(default_factory=dict)
    default_resolution_width: int = 1920
    default_resolution_height: int = 1080
    default_frame_rate: int = 30
    default_render_profile: str = "preview"
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    deleted_at: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "project_id": self.project_id,
            "name": self.name,
            "slug": self.slug,
            "description": self.description,
            "owner_id": self.owner_id,
            "status": self.status,
            "settings": self.settings,
            "default_resolution_width": self.default_resolution_width,
            "default_resolution_height": self.default_resolution_height,
            "default_frame_rate": self.default_frame_rate,
            "default_render_profile": self.default_render_profile,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "deleted_at": self.deleted_at,
        }


@dataclass
class Sequence:
    sequence_id: str = field(default_factory=generate_uuid)
    project_id: str = ""
    title: str = ""
    ordering: int = 0
    status: str = "draft"
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())

    def to_dict(self) -> dict[str, Any]:
        return {
            "sequence_id": self.sequence_id,
            "project_id": self.project_id,
            "title": self.title,
            "ordering": self.ordering,
            "status": self.status,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


@dataclass
class Scene:
    scene_id: str = field(default_factory=generate_uuid)
    sequence_id: str = ""
    title: Optional[str] = None
    description: Optional[str] = None
    duration_frames: int = 0
    frame_rate: int = 30
    canvas_width: int = 1920
    canvas_height: int = 1080
    background_color: str = "#000000"
    status: str = "draft"
    vsdl_document: dict[str, Any] = field(default_factory=dict)
    vsdl_version: str = "1.0.0"
    validation_errors: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    approved_at: Optional[str] = None
    approved_by: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "scene_id": self.scene_id,
            "sequence_id": self.sequence_id,
            "title": self.title,
            "description": self.description,
            "duration_frames": self.duration_frames,
            "frame_rate": self.frame_rate,
            "canvas_width": self.canvas_width,
            "canvas_height": self.canvas_height,
            "background_color": self.background_color,
            "status": self.status,
            "vsdl_document": self.vsdl_document,
            "vsdl_version": self.vsdl_version,
            "validation_errors": self.validation_errors,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "approved_at": self.approved_at,
            "approved_by": self.approved_by,
        }


@dataclass
class Shot:
    shot_id: str = field(default_factory=generate_uuid)
    scene_id: str = ""
    shot_index: int = 0
    start_frame: int = 0
    end_frame: int = 0
    duration_frames: int = 0
    camera_config: dict[str, Any] = field(default_factory=dict)
    layer_refs: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())

    def to_dict(self) -> dict[str, Any]:
        return {
            "shot_id": self.shot_id,
            "scene_id": self.scene_id,
            "shot_index": self.shot_index,
            "start_frame": self.start_frame,
            "end_frame": self.end_frame,
            "duration_frames": self.duration_frames,
            "camera_config": self.camera_config,
            "layer_refs": self.layer_refs,
            "created_at": self.created_at,
        }


@dataclass
class Asset:
    asset_id: str = field(default_factory=generate_uuid)
    project_id: str = ""
    type: str = ""
    name: str = ""
    display_name: Optional[str] = None
    description: Optional[str] = None
    current_version_id: Optional[str] = None
    status: str = "active"
    style_id: Optional[str] = None
    tags: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    deprecated_at: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "asset_id": self.asset_id,
            "project_id": self.project_id,
            "type": self.type,
            "name": self.name,
            "display_name": self.display_name,
            "description": self.description,
            "current_version_id": self.current_version_id,
            "status": self.status,
            "style_id": self.style_id,
            "tags": self.tags,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "deprecated_at": self.deprecated_at,
        }


@dataclass
class AssetVersion:
    version_id: str = field(default_factory=generate_uuid)
    asset_id: str = ""
    version: str = ""
    status: str = "draft"
    metadata: dict[str, Any] = field(default_factory=dict)
    technical_metadata: dict[str, Any] = field(default_factory=dict)
    approved_by: Optional[str] = None
    approved_at: Optional[str] = None
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())

    def to_dict(self) -> dict[str, Any]:
        return {
            "version_id": self.version_id,
            "asset_id": self.asset_id,
            "version": self.version,
            "status": self.status,
            "metadata": self.metadata,
            "technical_metadata": self.technical_metadata,
            "approved_by": self.approved_by,
            "approved_at": self.approved_at,
            "created_at": self.created_at,
        }


@dataclass
class RenderJob:
    job_id: str = field(default_factory=generate_uuid)
    project_id: str = ""
    scene_id: Optional[str] = None
    renderer_id: str = "remotion"
    profile_name: str = "preview"
    status: str = "queued"
    priority: int = 0
    input_hash: str = ""
    output_uri: Optional[str] = None
    frames_total: Optional[int] = None
    frames_completed: int = 0
    error_message: Optional[str] = None
    error_code: Optional[str] = None
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    celery_task_id: Optional[str] = None
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())

    def to_dict(self) -> dict[str, Any]:
        return {
            "job_id": self.job_id,
            "project_id": self.project_id,
            "scene_id": self.scene_id,
            "renderer_id": self.renderer_id,
            "profile_name": self.profile_name,
            "status": self.status,
            "priority": self.priority,
            "input_hash": self.input_hash,
            "output_uri": self.output_uri,
            "frames_total": self.frames_total,
            "frames_completed": self.frames_completed,
            "error_message": self.error_message,
            "error_code": self.error_code,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


@dataclass
class Approval:
    approval_id: str = field(default_factory=generate_uuid)
    project_id: str = ""
    object_type: str = ""
    object_id: str = ""
    object_version: Optional[str] = None
    decision: str = "pending"
    requested_by: str = ""
    decided_by: Optional[str] = None
    comments: Optional[str] = None
    requested_at: str = field(default_factory=lambda: datetime.now().isoformat())
    decided_at: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "approval_id": self.approval_id,
            "project_id": self.project_id,
            "object_type": self.object_type,
            "object_id": self.object_id,
            "object_version": self.object_version,
            "decision": self.decision,
            "requested_by": self.requested_by,
            "decided_by": self.decided_by,
            "comments": self.comments,
            "requested_at": self.requested_at,
            "decided_at": self.decided_at,
        }


@dataclass
class VisualBibleModel:
    """Stored Visual Bible model."""
    bible_id: str = field(default_factory=generate_uuid)
    project_id: str = ""
    version: str = "v1.0.0"
    status: str = "draft"
    color_palette: dict[str, Any] = field(default_factory=dict)
    typography: dict[str, Any] = field(default_factory=dict)
    strokes: dict[str, Any] = field(default_factory=dict)
    easing: dict[str, Any] = field(default_factory=dict)
    camera_grammar: dict[str, Any] = field(default_factory=dict)
    transitions: dict[str, Any] = field(default_factory=dict)
    character_assets: dict[str, Any] = field(default_factory=dict)
    environment_assets: dict[str, Any] = field(default_factory=dict)
    prop_assets: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    approved_by: Optional[str] = None
    approved_at: Optional[str] = None
    change_log: list[str] = field(default_factory=list)


@dataclass
class SceneVisualPlanModel:
    """Stored Scene Visual Plan model."""
    plan_id: str = field(default_factory=generate_uuid)
    project_id: str = ""
    scene_id: str = ""
    scene_number: int = 0
    script_elements: list[str] = field(default_factory=list)
    visual_mappings: list[str] = field(default_factory=list)
    visual_elements: list[str] = field(default_factory=list)
    shot_breakdown: list[str] = field(default_factory=list)
    approval_status: str = "pending"
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())


@dataclass
class ApprovalRequestModel:
    """Stored Approval Request model."""
    request_id: str = field(default_factory=generate_uuid)
    project_id: str = ""
    approval_type: str = ""
    object_type: str = ""
    object_id: str = ""
    object_version: str = ""
    title: str = ""
    description: str = ""
    payload: dict[str, Any] = field(default_factory=dict)
    requested_by: str = ""
    requested_at: str = field(default_factory=lambda: datetime.now().isoformat())
    priority: str = "normal"
    deadline: Optional[str] = None
    status: str = "pending"
    decided_by: Optional[str] = None
    decided_at: Optional[str] = None
    decision_notes: str = ""
    history: list[str] = field(default_factory=list)
    consistency_report: Optional[dict[str, Any]] = None
    changed_fields: list[str] = field(default_factory=list)
    comparison_url: Optional[str] = None


@dataclass
class AssetModel:
    """Stored Asset model."""
    asset_id: str = field(default_factory=generate_uuid)
    project_id: str = ""
    type: str = ""
    name: str = ""
    display_name: str = ""
    description: str = ""
    current_version: str = "v1.0.0"
    status: str = "draft"
    visual_spec: dict[str, Any] = field(default_factory=dict)
    geometry: dict[str, Any] = field(default_factory=dict)
    rig: Optional[dict[str, Any]] = None
    poses: dict[str, Any] = field(default_factory=dict)
    expressions: dict[str, Any] = field(default_factory=dict)
    variants: dict[str, Any] = field(default_factory=dict)
    visual_bible_ref: Optional[str] = None
    style_profile_id: Optional[str] = None
    tags: list[str] = field(default_factory=list)
    created_by: str = ""
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    approved_by: Optional[str] = None
    approved_at: Optional[str] = None
    approval_notes: str = ""


@dataclass
class StoryboardPlanModel:
    """Stored Storyboard Plan model."""
    plan_id: str = field(default_factory=generate_uuid)
    project_id: str = ""
    sequence_id: Optional[str] = None
    title: str = ""
    description: str = ""
    status: str = "draft"
    version: str = "v1.0.0"
    visual_bible_ref: Optional[str] = None
    style_profile_id: Optional[str] = None
    scenes: list[str] = field(default_factory=list)
    created_by: str = ""
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    approved_by: Optional[str] = None
    approved_at: Optional[str] = None
    approval_notes: str = ""
    consistency_report: Optional[dict[str, Any]] = None
    approval_request_id: Optional[str] = None


__all__ = [
    "Project",
    "Sequence",
    "Scene",
    "Shot",
    "Asset",
    "AssetVersion",
    "RenderJob",
    "Approval",
    "VisualBibleModel",
    "SceneVisualPlanModel",
    "ApprovalRequestModel",
    "AssetModel",
    "StoryboardPlanModel",
    "generate_uuid",
]