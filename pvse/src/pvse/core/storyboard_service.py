"""Storyboard service - business logic for storyboard plan generation and storage.

Wires the StoryboardGenerator (AI-assisted storyboard generation with
consistency enforcement) to the storage layer via StoryboardPlanRepository.
"""

from typing import Any, Optional
from uuid import UUID

from pvse.domain.script_analyzer import ScriptAnalyzer
from pvse.domain.visual_bible import VisualBible
from pvse.domain.consistency_validator import ConsistencyValidator
from pvse.domain.approval_workflow import ApprovalWorkflow
from pvse.domain.storyboard_planner import StoryboardPlanner
from pvse.domain.storyboard_generator import StoryboardGenerator
from pvse.storage.repositories.storyboard_plan_repository import StoryboardPlanRepository


class StoryboardService:
    """Service layer for storyboard plan generation, retrieval, and approval."""

    def __init__(
        self,
        script_analyzer: ScriptAnalyzer,
        visual_bible: VisualBible,
        approval_workflow: ApprovalWorkflow,
        storyboard_plan_repository: StoryboardPlanRepository,
        storyboard_planner: Optional[StoryboardPlanner] = None,
    ):
        self._script_analyzer = script_analyzer
        self._visual_bible = visual_bible
        self._approval_workflow = approval_workflow
        self._plan_repo = storyboard_plan_repository
        self._generator = StoryboardGenerator(
            script_analyzer=script_analyzer,
            visual_bible=visual_bible,
            storyboard_planner=storyboard_planner,
            consistency_validator=ConsistencyValidator(visual_bible),
            approval_workflow=approval_workflow,
        )

    def get_generator(self) -> StoryboardGenerator:
        """Get the underlying generator."""
        return self._generator

    async def generate(self,
                       project_id: str,
                       script_text: str,
                       title: str = "",
                       created_by: str = "ai") -> dict[str, Any]:
        """Generate a storyboard plan from a script and persist it.

        Returns the stored plan record.
        """
        plan = self._generator.generate(
            project_id=project_id,
            script_text=script_text,
            title=title,
            created_by=created_by,
        )
        record = plan.to_dict()
        # The in-memory store keys records by "id"; align it with plan_id
        record["id"] = record.get("plan_id") or plan.plan_id
        stored = await self._plan_repo.create(record)
        stored["plan_id"] = stored.get("plan_id") or plan.plan_id
        return stored

    async def get(self, plan_id: UUID) -> Optional[dict[str, Any]]:
        """Get a stored storyboard plan by ID."""
        return await self._plan_repo.get_by_id(plan_id)

    def submit(self, plan_id: str, submitted_by: str) -> bool:
        """Submit a plan for approval via the planner."""
        return self._generator.storyboard_planner.submit_for_approval(plan_id, submitted_by)

    def approve(self, plan_id: str, approved_by: str, notes: str = "") -> bool:
        """Approve a plan via the planner."""
        return self._generator.storyboard_planner.approve_plan(plan_id, approved_by, notes)

    def reject(self, plan_id: str, decided_by: str, notes: str = "") -> bool:
        """Reject a plan via the planner."""
        return self._generator.storyboard_planner.reject_plan(plan_id, decided_by, notes)

    def request_changes(self, plan_id: str, decided_by: str, notes: str = "") -> bool:
        """Request changes to a plan via the planner."""
        return self._generator.storyboard_planner.request_changes(plan_id, decided_by, notes)


__all__ = ["StoryboardService"]
