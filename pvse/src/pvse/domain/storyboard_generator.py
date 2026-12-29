"""Storyboard Generator - AI-assisted storyboard draft generation with consistency enforcement.

The generator uses the ScriptAnalyzer (analysis) and the Visual Bible
(asset version resolution) to produce storyboard scenes and shots from a
script. Every generated decision is traceable to source script elements,
asset versions are locked from the Visual Bible at scene creation time,
and a consistency validation pass runs on every scene before the plan
may be submitted for approval.

Design principles (same as Phase 1):
1. AI generates storyboard/VSDL proposals, never arbitrary render code
2. Every storyboard decision traces back to script elements
3. Consistency validation is mandatory before approval
4. Asset versions are locked when first referenced
"""

from typing import Any, Dict, List, Optional

from pvse.domain.storyboard_planner import (
    StoryboardPlanner,
    StoryboardPlan,
    StoryboardScene,
    StoryboardShot,
)
from pvse.domain.script_analyzer import (
    ScriptAnalyzer,
    SceneVisualPlan,
    ShotPlan,
    VisualElement,
    VisualMapping,
)
from pvse.domain.approval_workflow import ApprovalWorkflow, ApprovalType, ApprovalPriority
from pvse.domain.consistency_validator import ConsistencyValidator


class StoryboardGenerator:
    """Generates storyboards from scripts with full consistency enforcement."""

    def __init__(self,
                 script_analyzer: ScriptAnalyzer,
                 visual_bible: Any,
                 storyboard_planner: Optional[StoryboardPlanner] = None,
                 consistency_validator: Optional[ConsistencyValidator] = None,
                 approval_workflow: Optional[ApprovalWorkflow] = None) -> None:
        self.script_analyzer = script_analyzer
        self.visual_bible = visual_bible
        self.storyboard_planner = storyboard_planner if storyboard_planner is not None else StoryboardPlanner(
            consistency_validator=consistency_validator,
        )
        if self.storyboard_planner.consistency_validator is None and consistency_validator is not None:
            self.storyboard_planner.consistency_validator = consistency_validator
        self.consistency_validator = consistency_validator
        self.approval_workflow = approval_workflow

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def generate(self,
                 project_id: str,
                 script_text: str,
                 title: str = "",
                 created_by: str = "ai") -> StoryboardPlan:
        """Generate a complete storyboard plan from a script.

        The plan is created in DRAFT status. Consistency is validated
        automatically, and an approval request is created (if an
        approval workflow is wired). Human approval is still required
        before the plan can be marked approved.
        """
        plan = self.storyboard_planner.create_plan(
            project_id=project_id,
            title=title or f"Storyboard: {project_id}",
            description="AI-assisted storyboard generated from script",
            created_by=created_by,
        )

        elements = self.script_analyzer.analyze_script(script_text)
        scene_numbers = self._ordered_scene_numbers(elements)
        for scene_number in scene_numbers:
            self._generate_scene(plan, scene_number, elements)

        # Mandatory consistency validation over all scenes
        if self.storyboard_planner.consistency_validator is not None:
            plan.consistency_report = self.storyboard_planner.validate_plan_consistency(plan.plan_id)

        # Approval request (human gate) - created but not auto-approved
        if self.approval_workflow is not None:
            request = self.approval_workflow.create_request(
                approval_type=ApprovalType.SCENE_PLAN,
                object_type="storyboard_plan",
                object_id=plan.plan_id,
                object_version=plan.version,
                title=f"Storyboard Plan: {plan.title}",
                description=f"Storyboard plan with {len(plan.scenes)} scene(s) generated from script",
                payload=plan.to_dict(),
                requested_by=created_by,
                changed_fields=["scenes", "shots"],
                priority=ApprovalPriority.HIGH if (plan.consistency_report and plan.consistency_report["has_errors"]) else ApprovalPriority.NORMAL,
            )
            if request is not None:
                plan.approval_request_id = request.request_id

        return plan

    # ------------------------------------------------------------------
    # Scene generation
    # ------------------------------------------------------------------

    def _generate_scene(self, plan: StoryboardPlan, scene_number: int, elements: List[Any]) -> StoryboardScene:
        """Generate a single storyboard scene from the script elements of one scene."""
        scene_elements = [e for e in elements if e.scene_number == scene_number]
        visual_plan = self.script_analyzer.create_visual_plan(scene_elements, scene_number)

        heading = next((e.text for e in scene_elements if e.type.value == "scene_heading"), None)
        action_texts = [e.text for e in scene_elements if e.type.value == "action"]
        title = heading or f"Scene {scene_number}"
        description = action_texts[0] if action_texts else (heading or "")

        duration_frames = sum(s.duration_frames for s in visual_plan.shot_breakdown)

        scene = self.storyboard_planner.add_scene_to_plan(
            plan_id=plan.plan_id,
            scene_number=scene_number,
            title=title,
            description=description,
            duration_frames=duration_frames,
            source_script_text="\n".join(e.text for e in scene_elements),
            source_script_elements=[e.element_id for e in scene_elements],
        )

        # Record visual elements (traceable) on the scene
        for element in visual_plan.visual_elements:
            scene.visual_elements.append({
                "type": element.type.value,
                "name": element.name,
                "asset_ref": self._resolve_asset_ref(element.visual_bible_ref) if element.visual_bible_ref else None,
                "source_script_elements": list(element.source_script_elements),
            })

        # Add shots from the visual plan's shot breakdown
        all_mappings = visual_plan.visual_mappings
        for shot_plan in visual_plan.shot_breakdown:
            layers = []
            for index, layer in enumerate(shot_plan.layers):
                layers.append(self._layer_from_shot_plan(layer, index, plan.plan_id, scene.scene_id))

            camera = self._normalize_camera(shot_plan.camera)

            shot_source = set(shot_plan.source_script_elements)
            visual_names = [
                e.name
                for e in visual_plan.visual_elements
                if set(e.source_script_elements) & shot_source
            ]
            confidences = [
                m.confidence
                for m in all_mappings
                if m.script_element_id in shot_source
            ]
            confidence = min(confidences) if confidences else 1.0

            shot = self.storyboard_planner.add_shot_to_scene(
                plan_id=plan.plan_id,
                scene_id=scene.scene_id,
                shot_number=shot_plan.shot_number,
                description=shot_plan.description,
                duration_frames=shot_plan.duration_frames,
                camera=camera,
                layers=layers,
                source_script_elements=shot_plan.source_script_elements,
                visual_elements=visual_names,
            )
            shot.confidence = confidence

        # Lock asset versions for all visual elements referenced in the scene
        for element in visual_plan.visual_elements:
            if not element.visual_bible_ref:
                continue
            resolved = self._resolve_asset_ref(element.visual_bible_ref)
            if resolved is None:
                continue
            self.storyboard_planner.lock_asset_reference(
                plan_id=plan.plan_id,
                scene_id=scene.scene_id,
                asset_id=resolved["asset_id"],
                version=resolved["version"],
                role=resolved["role"],
            )

        return scene

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _ordered_scene_numbers(self, elements: List[Any]) -> List[int]:
        """Return unique scene numbers in order of first appearance."""
        seen = set()
        ordered = []
        for e in elements:
            if e.scene_number is not None and e.scene_number not in seen:
                seen.add(e.scene_number)
                ordered.append(e.scene_number)
        return ordered

    def _resolve_asset_ref(self, ref: Any) -> Optional[Dict[str, str]]:
        """Resolve an asset reference (string 'type:name' or dict) to an
        {'asset_id', 'version', 'role'} dict using the Visual Bible."""
        if not ref:
            return None
        if isinstance(ref, dict):
            asset_id = ref.get("asset_id")
            version = ref.get("version")
            if not asset_id or not version:
                return None
            return {"asset_id": asset_id, "version": version, "role": ref.get("role", "prop")}
        if isinstance(ref, str) and ":" in ref:
            prefix, _, name = ref.partition(":")
            mapping = getattr(self.visual_bible, f"{prefix}_assets", None) if self.visual_bible is not None else None
            if not mapping:
                return None
            entry = mapping.get(name)
            if not entry:
                return None
            asset_id, _, version = entry.partition(":")
            return {"asset_id": asset_id, "version": version, "role": prefix}
        return None

    def _layer_from_shot_plan(self,
                              layer: Any,
                              index: int,
                              plan_id: str,
                              scene_id: str) -> Dict[str, Any]:
        """Convert a ShotPlan layer into a storyboard layer, locking the
        asset version on the scene."""
        if not isinstance(layer, dict):
            return {"layer_id": f"layer_{index}", "asset_ref": None, "z_index": 0}

        ref = layer.get("asset_ref")
        resolved = self._resolve_asset_ref(ref)
        if resolved is not None:
            # Lock the resolved version on the scene
            self.storyboard_planner.lock_asset_reference(
                plan_id=plan_id,
                scene_id=scene_id,
                asset_id=resolved["asset_id"],
                version=resolved["version"],
                role=resolved["role"],
            )
            asset_ref = {"asset_id": resolved["asset_id"], "version": resolved["version"]}
        elif isinstance(ref, dict):
            asset_ref = {
            "asset_id": str(ref.get("asset_id") or ""),
            "version": str(ref.get("version") or ""),
        }
        else:
            asset_ref = None

        return {
            "layer_id": f"layer_{index}",
            "asset_ref": asset_ref,
            "z_index": layer.get("z_index", 0),
        }

    @staticmethod
    def _normalize_camera(camera: Any) -> Dict[str, Any]:
        """Normalize a camera spec so movement is a dict with a 'type' key."""
        cam = dict(camera) if isinstance(camera, dict) else {}
        movement = cam.get("movement", "static")
        if isinstance(movement, str):
            cam["movement"] = {"type": movement}
        elif isinstance(movement, dict) and "type" not in movement:
            cam["movement"] = {"type": movement.get("type", "static")}
        return cam

    def get_plan(self, plan_id: str) -> Optional[StoryboardPlan]:
        return self.storyboard_planner.get_plan(plan_id)

    def get_plans_by_project(self, project_id: str) -> List[StoryboardPlan]:
        return self.storyboard_planner.get_plan_by_project(project_id)


__all__ = [
    "StoryboardGenerator",
]
