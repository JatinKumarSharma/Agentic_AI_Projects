"""Scene Production Pipeline - Orchestrates script-to-scene with consistency guarantees.

This pipeline orchestrates the complete flow:
Script -> Analysis -> Visual Plan -> Consistency Check -> Approval -> Production-Ready Scene

Every step has consistency validation and approval gates.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import uuid4
from enum import Enum

from pvse.domain.visual_bible import VisualBible
from pvse.domain.script_analyzer import ScriptAnalyzer, SceneVisualPlan, ShotPlan
from pvse.domain.consistency_validator import ConsistencyValidator, ConsistencyReport
from pvse.domain.approval_workflow import ApprovalPriority, ApprovalStatus, ApprovalType, ApprovalWorkflow
from pvse.domain.asset_studio import AssetStudio, Asset
from pvse.domain.visual_bible import VisualBible


class SceneProductionStatus(Enum):
    """Scene production pipeline status."""
    SCRIPT_ANALYSIS = "script_analysis"
    VISUAL_PLANNING = "visual_planning"
    CONSISTENCY_CHECK = "consistency_check"
    APPROVAL_PENDING = "approval_pending"
    APPROVED = "approved"
    CHANGES_REQUESTED = "changes_requested"
    PRODUCTION_READY = "production_ready"
    RENDERING = "rendering"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class SceneProductionContext:
    """Complete context for scene production."""
    context_id: str = field(default_factory=lambda: str(uuid4()))
    project_id: str = ""
    scene_number: int = 0
    
    # Input
    script_text: str = ""
    
    # Pipeline state
    status: SceneProductionStatus = SceneProductionStatus.SCRIPT_ANALYSIS
    current_step: str = ""
    
    # Outputs at each stage
    script_elements: List[Any] = field(default_factory=list)  # ScriptElement
    visual_plan: Optional[Any] = None  # SceneVisualPlan
    consistency_report: Optional[Any] = None  # ConsistencyReport
    approval_request_id: Optional[str] = None
    
    # Final output
    approved_scene_vsdl: Optional[Dict[str, Any]] = None
    
    # Metadata
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    created_by: str = ""
    
    # Error tracking
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


class SceneProductionPipeline:
    """Orchestrates the complete scene production pipeline with consistency guarantees."""
    
    def __init__(self,
                 project_id: str,
                 visual_bible: VisualBible,
                 asset_studio: "AssetStudio",
                 approval_workflow: "ApprovalWorkflow",
                 script_analyzer: "ScriptAnalyzer",
                 consistency_validator: "ConsistencyValidator"):
        self.project_id = project_id
        self.visual_bible = visual_bible
        self.asset_studio = asset_studio
        self.approval_workflow = approval_workflow
        self.script_analyzer = script_analyzer
        self.consistency_validator = consistency_validator
        
        self._contexts: Dict[str, SceneProductionContext] = {}
    
    def start_production(self, 
                         scene_number: int,
                         script_text: str,
                         created_by: str) -> SceneProductionContext:
        """Start scene production for a specific scene number."""
        context = SceneProductionContext(
            project_id=self.project_id,
            scene_number=scene_number,
            script_text=script_text,
            created_by=created_by,
        )
        self._contexts[context.context_id] = context
        
        # Step 1: Script Analysis
        self._run_script_analysis(context)
        
        return context
    
    def _run_script_analysis(self, context: SceneProductionContext) -> None:
        """Step 1: Analyze script and create visual plan."""
        context.status = SceneProductionStatus.SCRIPT_ANALYSIS
        context.current_step = "script_analysis"
        
        # Parse script
        script_elements = self.script_analyzer.analyze_script(context.script_text)
        context.script_elements = script_elements
        
        # Create visual plan for this scene
        visual_plan = self.script_analyzer.create_visual_plan(
            script_elements, context.scene_number
        )
        context.visual_plan = visual_plan
        
        # Check if we have all required assets
        missing_assets = self._check_asset_availability(visual_plan)
        if missing_assets:
            context.warnings.append(f"Missing assets: {missing_assets}")
            context.warnings.append("Create missing assets before proceeding")
        
        context.status = SceneProductionStatus.VISUAL_PLANNING
        context.current_step = "visual_planning"
        context.updated_at = datetime.now().isoformat()
    
    def _check_asset_availability(self, visual_plan: Any) -> List[str]:
        """Check if all required assets exist in studio."""
        missing = []
        for element in visual_plan.visual_elements:
            asset_name = element.name
            asset_type = element.type.value
            
            if asset_type == "character":
                if not self.asset_studio.get_character(asset_name):
                    missing.append(f"character:{asset_name}")
            elif asset_type == "environment":
                if not self.asset_studio.get_environment(asset_name):
                    missing.append(f"environment:{asset_name}")
            elif asset_type == "prop":
                if not self.asset_studio.get_prop(asset_name):
                    missing.append(f"prop:{asset_name}")
        return missing
    
    def run_consistency_check(self, context_id: str) -> ConsistencyReport:
        """Step 2: Run consistency validation on visual plan."""
        context = self._contexts.get(context_id)
        if not context:
            raise ValueError(f"Context {context_id} not found")
        
        context.status = SceneProductionStatus.CONSISTENCY_CHECK
        context.current_step = "consistency_check"
        
        # Convert visual plan to VSDL for validation
        vsdl_doc = self._visual_plan_to_vsdl(context.visual_plan)
        
        # Run consistency validation
        report = self.consistency_validator.validate_scene(vsdl_doc)
        context.consistency_report = report
        
        if report.has_errors:
            context.status = SceneProductionStatus.FAILED
            context.errors.append(f"Consistency check failed: {report.error_count} errors")
        else:
            context.status = SceneProductionStatus.APPROVAL_PENDING
        
        context.updated_at = datetime.now().isoformat()
        return report
    
    def _visual_plan_to_vsdl(self, visual_plan: Any) -> Dict[str, Any]:
        """Convert visual plan to VSDL document for validation."""
        shots = []
        for i, shot in enumerate(visual_plan.shot_breakdown):
            layers: List[Dict[str, Any]] = []
            for layer in shot.layers:
                layers.append({
                    "layer_id": f"layer_{len(layers)}",
                    "asset_ref": {"asset_id": layer["asset_ref"], "version": "v1.0.0"},
                    "z_index": layer.get("z_index", 0),
                })
            
            shots.append({
                "shot_id": shot.shot_id,
                "start_frame": shot.duration_frames * i,  # Simplified
                "end_frame": shot.duration_frames * (i + 1),
                "camera": {
                    "type": shot.camera.get("type", "orthographic"),
                    "movement": _normalize_camera_movement(shot.camera.get("movement", {"type": "static"})),
                },
                "layers": layers,
            })
        
        return {
            "schema_version": "1.0.0",
            "project_id": self.project_id,
            "scene_id": visual_plan.scene_id,
            "canvas": {"width": 1920, "height": 1080, "frame_rate": 30},
            "duration_frames": sum(s.duration_frames for s in visual_plan.shot_breakdown),
            "shots": shots,
        }
    
    def request_approval(self, context_id: str) -> str:
        """Step 3: Request approval for the visual plan."""
        context = self._contexts.get(context_id)
        if not context:
            raise ValueError(f"Context {context_id} not found")
        
        if context.status != SceneProductionStatus.APPROVAL_PENDING:
            raise ValueError("Context not ready for approval")
        
        # Create approval request
        visual_plan = context.visual_plan
        if visual_plan is None:
            raise ValueError(f"Context {context_id} has no visual plan")
        request_id = self.approval_workflow.create_request(
            approval_type=ApprovalType.SCENE_PLAN,
            object_type="scene_visual_plan",
            object_id=visual_plan.scene_id,
            object_version="v1.0.0",
            title=f"Scene {context.scene_number} Visual Plan",
            description=f"Visual plan for scene {context.scene_number}",
            payload=visual_plan.__dict__,
            requested_by=context.created_by,
            changed_fields=["visual_plan"],
            priority=ApprovalPriority.NORMAL,
        )
        
        if request_id is None:
            raise ValueError("Approval request could not be created")
        context.approval_request_id = request_id.request_id
        context.status = SceneProductionStatus.APPROVAL_PENDING
        context.updated_at = datetime.now().isoformat()
        
        return request_id.request_id
    
    def check_approval(self, context_id: str) -> bool:
        """Check if approval has been granted."""
        context = self._contexts.get(context_id)
        if not context or not context.approval_request_id:
            return False
        
        for request in self.approval_workflow.completed_requests:
            if request.request_id == context.approval_request_id:
                if request.status == ApprovalStatus.APPROVED:
                    context.status = SceneProductionStatus.APPROVED
                    context.updated_at = datetime.now().isoformat()
                    return True
                elif request.status in (ApprovalStatus.REJECTED, ApprovalStatus.CHANGES_REQUESTED):
                    context.status = SceneProductionStatus.CHANGES_REQUESTED
                    context.errors.append(f"Approval {request.status.value}: {request.decision_notes}")
                    return False
        return False
    
    def finalize_scene(self, context_id: str) -> Dict[str, Any]:
        """Step 4: Generate final VSDL for production."""
        context = self._contexts.get(context_id)
        if not context:
            raise ValueError(f"Context {context_id} not found")
        
        if context.status != SceneProductionStatus.APPROVED:
            raise ValueError("Scene not approved")
        
        context.status = SceneProductionStatus.PRODUCTION_READY
        context.current_step = "finalizing"
        
        # Generate final VSDL
        vsdl_doc = self._visual_plan_to_vsdl(context.visual_plan)
        
        # Final consistency check
        final_report = self.consistency_validator.validate_scene(vsdl_doc)
        if final_report.has_errors:
            context.errors.append(f"Final consistency check failed: {final_report.error_count} errors")
            context.status = SceneProductionStatus.FAILED
            raise ValueError("Final consistency check failed")
        
        context.approved_scene_vsdl = vsdl_doc
        context.status = SceneProductionStatus.PRODUCTION_READY
        context.updated_at = datetime.now().isoformat()
        
        return vsdl_doc
    
    def get_context(self, context_id: str) -> Optional[SceneProductionContext]:
        return self._contexts.get(context_id)
    
    def get_pipeline_status(self, context_id: str) -> Dict[str, Any]:
        """Get complete pipeline status for a context."""
        context = self._contexts.get(context_id)
        if not context:
            return {"error": "Context not found"}
        
        return {
            "context_id": context.context_id,
            "scene_number": context.scene_number,
            "status": context.status.value,
            "current_step": context.current_step,
            "script_elements_count": len(context.script_elements),
            "visual_elements_count": len(context.visual_plan.visual_elements) if context.visual_plan else 0,
            "shots_planned": len(context.visual_plan.shot_breakdown) if context.visual_plan else 0,
            "consistency_errors": context.consistency_report.error_count if context.consistency_report else 0,
            "consistency_warnings": context.consistency_report.warning_count if context.consistency_report else 0,
            "approval_status": "pending" if context.approval_request_id else "not_requested",
            "errors": context.errors,
            "warnings": context.warnings,
        }


def _normalize_camera_movement(movement: Any) -> Dict[str, Any]:
    """Normalize camera movement to a dict with a 'type' key."""
    if isinstance(movement, str):
        return {"type": movement}
    if isinstance(movement, dict):
        return movement
    return {"type": "static"}


__all__ = [
    "SceneProductionStatus",
    "SceneProductionContext",
    "SceneProductionPipeline",
]