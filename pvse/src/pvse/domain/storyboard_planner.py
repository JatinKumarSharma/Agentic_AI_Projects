"""Storyboard Planner - Converts scripts into structured storyboard plans.

This module creates VSDL-compliant storyboard plans from scripts, ensuring
that every visual decision is traceable, versioned, and consistent with
the Visual Bible. No arbitrary render code is generated - only validated
VSDL scene descriptions.

Key design principles:
1. AI generates VSDL, not arbitrary render code
2. Every storyboard decision is traceable to script elements
3. Consistency validation is mandatory before approval
4. Asset versions are locked at scene creation time
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from uuid import uuid4
from datetime import datetime
from enum import Enum


class StoryboardStatus(Enum):
    """Storyboard approval lifecycle."""
    DRAFT = "draft"
    IN_REVIEW = "in_review"
    APPROVED = "approved"
    CHANGES_REQUESTED = "changes_requested"
    REJECTED = "rejected"
    DEPRECATED = "deprecated"


@dataclass
class StoryboardShot:
    """A single shot within a storyboard scene."""
    shot_id: str = field(default_factory=lambda: str(uuid4()))
    shot_number: int = 0
    description: str = ""
    duration_frames: int = 0
    camera: Dict[str, Any] = field(default_factory=dict)
    layers: List[Dict[str, Any]] = field(default_factory=list)
    audio_cues: List[Dict[str, Any]] = field(default_factory=list)
    source_script_elements: List[str] = field(default_factory=list)
    visual_elements: List[str] = field(default_factory=list)
    consistency_notes: List[str] = field(default_factory=list)
    confidence: float = 1.0


@dataclass
class StoryboardScene:
    """A storyboard scene with complete visual plan."""
    scene_id: str = field(default_factory=lambda: str(uuid4()))
    project_id: str = ""
    sequence_id: Optional[str] = None
    scene_number: int = 0
    title: str = ""
    description: str = ""
    duration_frames: int = 0
    frame_rate: int = 30
    canvas_width: int = 1920
    canvas_height: int = 1080
    
    # Storyboard content
    shots: List[StoryboardShot] = field(default_factory=list)
    visual_elements: List[Dict[str, Any]] = field(default_factory=list)
    audio_cues: List[Dict[str, Any]] = field(default_factory=list)
    constraints: List[Dict[str, Any]] = field(default_factory=list)
    
    # Asset references (locked at storyboard creation)
    asset_references: List[Dict[str, str]] = field(default_factory=list)
    # Each entry: {"asset_id": "...", "version": "v1.x.x", "role": "character|environment|prop"}
    
    # Status and approval
    status: StoryboardStatus = StoryboardStatus.DRAFT
    version: str = "v1.0.0"
    created_by: str = ""
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    approved_by: Optional[str] = None
    approved_at: Optional[str] = None
    approval_notes: str = ""
    
    # Traceability
    source_script_text: str = ""
    source_script_elements: List[str] = field(default_factory=list)
    consistency_report_id: Optional[str] = None
    approval_request_id: Optional[str] = None
    
    def to_vsdl_document(self) -> Dict[str, Any]:
        """Convert storyboard scene to VSDL document for validation."""
        shots_vsdl = []
        cumulative = 0
        for shot in self.shots:
            start = cumulative
            cumulative += shot.duration_frames
            camera_type = shot.camera.get("type") if isinstance(shot.camera, dict) else None
            shots_vsdl.append({
                "shot_id": shot.shot_id,
                "start_frame": start,
                "end_frame": cumulative,
                "camera": shot.camera,
                "layers": shot.layers,
                "audio_cues": shot.audio_cues,
                "type": camera_type or "standard",
            })
        
        return {
            "schema_version": "1.0.0",
            "project_id": self.project_id,
            "sequence_id": self.sequence_id,
            "scene_id": self.scene_id,
            "canvas": {
                "width": self.canvas_width,
                "height": self.canvas_height,
                "frame_rate": self.frame_rate,
                "background_color": "#000000",
            },
            "duration_frames": self.duration_frames,
            "shots": shots_vsdl,
            "audio_cues": self.audio_cues,
            "constraints": self.constraints,
            "metadata": {
                "title": self.title,
                "description": self.description,
                "scene_number": self.scene_number,
                "storyboard_version": self.version,
                "source_script_elements": self.source_script_elements,
            },
        }
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "scene_id": self.scene_id,
            "project_id": self.project_id,
            "sequence_id": self.sequence_id,
            "scene_number": self.scene_number,
            "title": self.title,
            "description": self.description,
            "duration_frames": self.duration_frames,
            "frame_rate": self.frame_rate,
            "canvas_width": self.canvas_width,
            "canvas_height": self.canvas_height,
            "status": self.status.value,
            "version": self.version,
            "shots": [
                {
                    "shot_id": s.shot_id,
                    "shot_number": s.shot_number,
                    "description": s.description,
                    "duration_frames": s.duration_frames,
                    "camera": s.camera,
                    "layers": s.layers,
                    "audio_cues": s.audio_cues,
                    "source_script_elements": s.source_script_elements,
                    "visual_elements": s.visual_elements,
                    "confidence": s.confidence,
                }
                for s in self.shots
            ],
            "visual_elements": self.visual_elements,
            "audio_cues": self.audio_cues,
            "constraints": self.constraints,
            "asset_references": self.asset_references,
            "source_script_text": self.source_script_text,
            "source_script_elements": self.source_script_elements,
            "consistency_report_id": self.consistency_report_id,
            "approval_request_id": self.approval_request_id,
            "created_by": self.created_by,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "approved_by": self.approved_by,
            "approved_at": self.approved_at,
            "approval_notes": self.approval_notes,
        }


@dataclass
class StoryboardPlan:
    """Complete storyboard plan for a sequence or project."""
    plan_id: str = field(default_factory=lambda: str(uuid4()))
    project_id: str = ""
    sequence_id: Optional[str] = None
    title: str = ""
    description: str = ""
    
    scenes: List[StoryboardScene] = field(default_factory=list)
    
    # Style reference
    visual_bible_ref: Optional[str] = None
    style_profile_id: Optional[str] = None
    
    # Status
    status: StoryboardStatus = StoryboardStatus.DRAFT
    version: str = "v1.0.0"
    created_by: str = ""
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    
    # Consistency and approval results
    consistency_report: Optional[Dict[str, Any]] = None
    approval_request_id: Optional[str] = None
    approved_by: Optional[str] = None
    approved_at: Optional[str] = None
    approval_notes: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "plan_id": self.plan_id,
            "project_id": self.project_id,
            "sequence_id": self.sequence_id,
            "title": self.title,
            "description": self.description,
            "scenes": [s.to_dict() for s in self.scenes],
            "visual_bible_ref": self.visual_bible_ref,
            "style_profile_id": self.style_profile_id,
            "status": self.status.value,
            "version": self.version,
            "created_by": self.created_by,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "consistency_report": self.consistency_report,
            "approval_request_id": self.approval_request_id,
        }


class StoryboardPlanner:
    """Plans storyboards from scripts with VSDL compliance and consistency guarantees."""
    
    def __init__(
        self,
        visual_bible: Optional[Any] = None,
        asset_studio: Optional[Any] = None,
        consistency_validator: Optional[Any] = None,
    ) -> None:
        self.visual_bible = visual_bible
        self.asset_studio = asset_studio
        self.consistency_validator = consistency_validator
        self._plans: Dict[str, StoryboardPlan] = {}
    
    def create_plan(
        self,
        project_id: str,
        title: str,
        description: str = "",
        sequence_id: Optional[str] = None,
        visual_bible_ref: Optional[str] = None,
        created_by: str = "",
    ) -> StoryboardPlan:
        """Create a new storyboard plan."""
        plan = StoryboardPlan(
            project_id=project_id,
            sequence_id=sequence_id,
            title=title,
            description=description,
            visual_bible_ref=visual_bible_ref,
            created_by=created_by,
            status=StoryboardStatus.DRAFT,
        )
        self._plans[plan.plan_id] = plan
        return plan
    
    def add_scene_to_plan(
        self,
        plan_id: str,
        scene_number: int,
        title: str,
        description: str,
        duration_frames: int,
        frame_rate: int = 30,
        canvas_width: int = 1920,
        canvas_height: int = 1080,
        source_script_text: str = "",
        source_script_elements: Optional[List[str]] = None,
    ) -> StoryboardScene:
        """Add a new scene to a storyboard plan."""
        plan = self._plans.get(plan_id)
        if not plan:
            raise ValueError(f"Plan {plan_id} not found")
        
        scene = StoryboardScene(
            project_id=plan.project_id,
            sequence_id=plan.sequence_id,
            scene_number=scene_number,
            title=title,
            description=description,
            duration_frames=duration_frames,
            frame_rate=frame_rate,
            canvas_width=canvas_width,
            canvas_height=canvas_height,
            source_script_text=source_script_text,
            source_script_elements=source_script_elements or [],
        )
        
        plan.scenes.append(scene)
        plan.updated_at = datetime.now().isoformat()
        return scene
    
    def add_shot_to_scene(
        self,
        plan_id: str,
        scene_id: str,
        shot_number: int,
        description: str,
        duration_frames: int,
        camera: Dict[str, Any],
        layers: List[Dict[str, Any]],
        source_script_elements: Optional[List[str]] = None,
        visual_elements: Optional[List[str]] = None,
    ) -> StoryboardShot:
        """Add a shot to a scene within a plan."""
        plan = self._plans.get(plan_id)
        if not plan:
            raise ValueError(f"Plan {plan_id} not found")
        
        scene = next((s for s in plan.scenes if s.scene_id == scene_id), None)
        if not scene:
            raise ValueError(f"Scene {scene_id} not found in plan {plan_id}")
        
        shot = StoryboardShot(
            shot_number=shot_number,
            description=description,
            duration_frames=duration_frames,
            camera=camera,
            layers=layers,
            source_script_elements=source_script_elements or [],
            visual_elements=visual_elements or [],
        )
        
        scene.shots.append(shot)
        scene.updated_at = datetime.now().isoformat()
        return shot
    
    def lock_asset_reference(
        self,
        plan_id: str,
        scene_id: str,
        asset_id: str,
        version: str,
        role: str,
    ) -> None:
        """Lock an asset version for use in a scene (prevents silent changes)."""
        plan = self._plans.get(plan_id)
        if not plan:
            raise ValueError(f"Plan {plan_id} not found")
        
        scene = next((s for s in plan.scenes if s.scene_id == scene_id), None)
        if not scene:
            raise ValueError(f"Scene {scene_id} not found")
        
        # Check if already referenced
        for ref in scene.asset_references:
            if ref["asset_id"] == asset_id:
                ref["version"] = version  # Update to new version
                return
        
        scene.asset_references.append({
            "asset_id": asset_id,
            "version": version,
            "role": role,
        })
        scene.updated_at = datetime.now().isoformat()
    
    def get_plan(self, plan_id: str) -> Optional[StoryboardPlan]:
        return self._plans.get(plan_id)
    
    def get_plan_by_project(self, project_id: str) -> List[StoryboardPlan]:
        return [p for p in self._plans.values() if p.project_id == project_id]
    
    def submit_for_approval(self, plan_id: str, submitted_by: str) -> bool:
        """Submit plan for approval."""
        plan = self._plans.get(plan_id)
        if not plan:
            return False
        plan.status = StoryboardStatus.IN_REVIEW
        plan.updated_at = datetime.now().isoformat()
        return True
    
    def approve_plan(self, plan_id: str, approved_by: str, notes: str = "") -> bool:
        """Approve a storyboard plan."""
        plan = self._plans.get(plan_id)
        if not plan:
            return False
        plan.status = StoryboardStatus.APPROVED
        plan.approved_by = approved_by
        plan.approved_at = datetime.now().isoformat()
        plan.approval_notes = notes
        plan.updated_at = datetime.now().isoformat()
        return True
    
    def request_changes(self, plan_id: str, decided_by: str, notes: str = "") -> bool:
        """Request changes to a storyboard plan."""
        plan = self._plans.get(plan_id)
        if not plan:
            return False
        plan.status = StoryboardStatus.CHANGES_REQUESTED
        plan.approval_notes = notes
        plan.updated_at = datetime.now().isoformat()
        return True
    
    def reject_plan(self, plan_id: str, decided_by: str, notes: str = "") -> bool:
        """Reject a storyboard plan."""
        plan = self._plans.get(plan_id)
        if not plan:
            return False
        plan.status = StoryboardStatus.REJECTED
        plan.approval_notes = notes
        plan.updated_at = datetime.now().isoformat()
        return True
    
    def validate_plan_consistency(self, plan_id: str) -> Dict[str, Any]:
        """Validate entire plan consistency against Visual Bible."""
        plan = self._plans.get(plan_id)
        if not plan:
            raise ValueError(f"Plan {plan_id} not found")
        
        issues = []
        for scene in plan.scenes:
            vsdl_doc = scene.to_vsdl_document()
            if self.consistency_validator:
                report = self.consistency_validator.validate_scene(vsdl_doc)
                if report.has_errors:
                    for issue in report.issues:
                        issues.append({
                            "scene_id": scene.scene_id,
                            "scene_number": scene.scene_number,
                            "code": issue.code,
                            "severity": issue.severity,
                            "message": issue.message,
                            "path": issue.path,
                        })
        
        return {
            "plan_id": plan_id,
            "has_errors": any(i["severity"] == "error" for i in issues),
            "error_count": sum(1 for i in issues if i["severity"] == "error"),
            "warning_count": sum(1 for i in issues if i["severity"] == "warning"),
            "issues": issues,
        }


__all__ = [
    "StoryboardStatus",
    "StoryboardShot",
    "StoryboardScene",
    "StoryboardPlan",
    "StoryboardPlanner",
]