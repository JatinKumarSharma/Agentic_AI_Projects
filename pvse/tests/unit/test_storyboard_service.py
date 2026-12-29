"""Unit tests for the Storyboard Service."""

from uuid import UUID

import pytest

from pvse.domain.visual_bible import VisualBible
from pvse.domain.script_analyzer import ScriptAnalyzer
from pvse.domain.approval_workflow import ApprovalWorkflow
from pvse.storage.repositories.storyboard_plan_repository import StoryboardPlanRepository
from pvse.core.storyboard_service import StoryboardService

SCRIPT = """
INT. KURUKSHETRA - DAY

ARJUNA
I cannot fight.
"""


@pytest.fixture
def visual_bible():
    bible = VisualBible(project_id="test-project")
    bible.character_assets["arjuna"] = "asset_1:v1.0.0"
    bible.environment_assets["kurukshetra"] = "asset_2:v1.0.0"
    bible.camera_grammar.movement_rules = {"allowed": ["static", "slow_push_in", "follow"]}
    return bible


@pytest.fixture
def service(visual_bible):
    return StoryboardService(
        script_analyzer=ScriptAnalyzer(),
        visual_bible=visual_bible,
        approval_workflow=ApprovalWorkflow(project_id="test-project"),
        storyboard_plan_repository=StoryboardPlanRepository(),
    )


async def test_generate_persists_plan(service):
    record = await service.generate(project_id="test-project", script_text=SCRIPT)
    assert record["project_id"] == "test-project"
    assert record["status"] == "draft"
    assert len(record["scenes"]) == 1
    # Stored record retrievable
    stored = await service.get(UUID(record["plan_id"]))
    assert stored is not None
    assert stored["plan_id"] == record["plan_id"]
    assert len(stored["scenes"]) == 1


async def test_submit_and_approve(service):
    record = await service.generate(project_id="test-project", script_text=SCRIPT)
    plan_id = record["plan_id"]

    assert service.submit(plan_id, "ai") is True
    plan = service.get_generator().get_plan(plan_id)
    assert plan.status.value == "in_review"

    assert service.approve(plan_id, "art_director", notes="Approved") is True
    assert plan.status.value == "approved"
    assert plan.approved_by == "art_director"

    assert service.reject(plan_id, "art_director", notes="no") is True
    assert plan.status.value == "rejected"


async def test_get_missing_plan(service):
    result = await service.get(UUID("00000000-0000-0000-0000-000000000000"))
    assert result is None


__all__ = [
    "test_generate_persists_plan",
    "test_submit_and_approve",
    "test_get_missing_plan",
]
