"""Unit tests for Storyboard Planner."""

import pytest
from pvse.domain.storyboard_planner import (
    StoryboardPlanner,
    StoryboardPlan,
    StoryboardScene,
    StoryboardShot,
    StoryboardStatus,
)


@pytest.fixture
def planner():
    """Create a storyboard planner."""
    return StoryboardPlanner()


def test_create_plan(planner):
    """Test creating a storyboard plan."""
    plan = planner.create_plan(
        project_id="test-project",
        title="Test Storyboard",
        description="Test description",
        created_by="creator_1",
    )
    
    assert plan.plan_id is not None
    assert plan.project_id == "test-project"
    assert plan.title == "Test Storyboard"
    assert plan.status == StoryboardStatus.DRAFT
    assert plan.created_by == "creator_1"


def test_add_scene_to_plan(planner):
    """Test adding a scene to a plan."""
    plan = planner.create_plan(
        project_id="test-project",
        title="Test",
        created_by="creator_1",
    )
    
    scene = planner.add_scene_to_plan(
        plan_id=plan.plan_id,
        scene_number=1,
        title="Opening Scene",
        description="Battlefield establishing shot",
        duration_frames=540,
        frame_rate=30,
        canvas_width=1920,
        canvas_height=1080,
        source_script_text="INT. BATTLEFIELD - DAY",
    )
    
    assert scene.scene_id is not None
    assert plan.project_id == scene.project_id
    assert scene.scene_number == 1
    assert scene.duration_frames == 540
    assert len(plan.scenes) == 1


def test_add_shot_to_scene(planner):
    """Test adding a shot to a scene."""
    plan = planner.create_plan(
        project_id="test-project",
        title="Test",
        created_by="creator_1",
    )
    scene = planner.add_scene_to_plan(
        plan_id=plan.plan_id,
        scene_number=1,
        title="Opening",
        description="Test",
        duration_frames=540,
    )
    
    shot = planner.add_shot_to_scene(
        plan_id=plan.plan_id,
        scene_id=scene.scene_id,
        shot_number=1,
        description="Establishing shot",
        duration_frames=180,
        camera={"type": "orthographic", "movement": {"type": "static"}},
        layers=[
            {
                "layer_id": "bg",
                "asset_ref": {"asset_id": "asset_1", "version": "v1.0.0"},
                "z_index": 0,
            },
        ],
    )
    
    assert shot.shot_id is not None
    assert shot.shot_number == 1
    assert shot.duration_frames == 180
    assert len(scene.shots) == 1


def test_lock_asset_reference(planner):
    """Test locking asset references in a scene."""
    plan = planner.create_plan(
        project_id="test-project",
        title="Test",
        created_by="creator_1",
    )
    scene = planner.add_scene_to_plan(
        plan_id=plan.plan_id,
        scene_number=1,
        title="Test",
        description="Test",
        duration_frames=540,
    )
    
    planner.lock_asset_reference(
        plan_id=plan.plan_id,
        scene_id=scene.scene_id,
        asset_id="char_arjuna",
        version="v1.2.0",
        role="character",
    )
    
    assert len(scene.asset_references) == 1
    assert scene.asset_references[0]["asset_id"] == "char_arjuna"
    assert scene.asset_references[0]["version"] == "v1.2.0"
    assert scene.asset_references[0]["role"] == "character"


def test_update_asset_version(planner):
    """Test updating an existing asset reference version."""
    plan = planner.create_plan(
        project_id="test-project",
        title="Test",
        created_by="creator_1",
    )
    scene = planner.add_scene_to_plan(
        plan_id=plan.plan_id,
        scene_number=1,
        title="Test",
        description="Test",
        duration_frames=540,
    )
    
    planner.lock_asset_reference(
        plan_id=plan.plan_id,
        scene_id=scene.scene_id,
        asset_id="char_arjuna",
        version="v1.0.0",
        role="character",
    )
    planner.lock_asset_reference(
        plan_id=plan.plan_id,
        scene_id=scene.scene_id,
        asset_id="char_arjuna",
        version="v1.1.0",
        role="character",
    )
    
    # Should update existing reference, not add duplicate
    assert len(scene.asset_references) == 1
    assert scene.asset_references[0]["version"] == "v1.1.0"


def test_submit_for_approval(planner):
    """Test submitting plan for approval."""
    plan = planner.create_plan(
        project_id="test-project",
        title="Test",
        created_by="creator_1",
    )
    
    result = planner.submit_for_approval(plan.plan_id, "creator_1")
    
    assert result is True
    assert plan.status == StoryboardStatus.IN_REVIEW


def test_approve_plan(planner):
    """Test approving a plan."""
    plan = planner.create_plan(
        project_id="test-project",
        title="Test",
        created_by="creator_1",
    )
    planner.submit_for_approval(plan.plan_id, "creator_1")
    
    result = planner.approve_plan(
        plan_id=plan.plan_id,
        approved_by="art_director",
        notes="Looks good",
    )
    
    assert result is True
    assert plan.status == StoryboardStatus.APPROVED
    assert plan.approved_by == "art_director"
    assert plan.approval_notes == "Looks good"


def test_request_changes(planner):
    """Test requesting changes to a plan."""
    plan = planner.create_plan(
        project_id="test-project",
        title="Test",
        created_by="creator_1",
    )
    planner.submit_for_approval(plan.plan_id, "creator_1")
    
    result = planner.request_changes(
        plan_id=plan.plan_id,
        decided_by="art_director",
        notes="Adjust camera movement",
    )
    
    assert result is True
    assert plan.status == StoryboardStatus.CHANGES_REQUESTED
    assert plan.approval_notes == "Adjust camera movement"


def test_reject_plan(planner):
    """Test rejecting a plan."""
    plan = planner.create_plan(
        project_id="test-project",
        title="Test",
        created_by="creator_1",
    )
    planner.submit_for_approval(plan.plan_id, "creator_1")
    
    result = planner.reject_plan(
        plan_id=plan.plan_id,
        decided_by="art_director",
        notes="Not consistent with visual bible",
    )
    
    assert result is True
    assert plan.status == StoryboardStatus.REJECTED


def test_validate_plan_consistency(planner):
    """Test plan consistency validation."""
    # Non-existent plan should raise ValueError
    with pytest.raises(ValueError, match="not found"):
        planner.validate_plan_consistency(plan_id="nonexistent")
    
    # Test with a real plan - no consistency validator configured, so no errors
    plan = planner.create_plan(
        project_id="test-project",
        title="Test",
        created_by="creator_1",
    )
    scene = planner.add_scene_to_plan(
        plan_id=plan.plan_id,
        scene_number=1,
        title="Test Scene",
        description="Test",
        duration_frames=540,
    )
    
    result = planner.validate_plan_consistency(plan.plan_id)
    
    assert result["plan_id"] == plan.plan_id
    assert result["error_count"] == 0  # No consistency validator configured
    assert result["issues"] == []


def test_plan_to_vsdl(planner):
    """Test converting plan scene to VSDL document."""
    plan = planner.create_plan(
        project_id="test-project",
        title="Test",
        created_by="creator_1",
    )
    scene = planner.add_scene_to_plan(
        plan_id=plan.plan_id,
        scene_number=1,
        title="Opening",
        description="Battlefield establishing",
        duration_frames=540,
    )
    planner.add_shot_to_scene(
        plan_id=plan.plan_id,
        scene_id=scene.scene_id,
        shot_number=1,
        description="Establishing shot",
        duration_frames=540,
        camera={"type": "orthographic", "movement": {"type": "static"}},
        layers=[
            {
                "layer_id": "bg",
                "asset_ref": {"asset_id": "asset_1", "version": "v1.0.0"},
                "z_index": 0,
            },
        ],
    )
    
    vsdl = scene.to_vsdl_document()
    
    assert vsdl["schema_version"] == "1.0.0"
    assert vsdl["project_id"] == "test-project"
    assert vsdl["scene_id"] == scene.scene_id
    assert vsdl["duration_frames"] == 540
    assert len(vsdl["shots"]) == 1
    assert vsdl["shots"][0]["shot_id"] == scene.shots[0].shot_id


def test_plan_serialization(planner):
    """Test plan serialization/deserialization round-trip."""
    plan = planner.create_plan(
        project_id="test-project",
        title="My Storyboard",
        description="A test storyboard",
        created_by="creator_1",
    )
    
    data = plan.to_dict()
    
    assert data["plan_id"] == plan.plan_id
    assert data["title"] == "My Storyboard"
    assert data["description"] == "A test storyboard"
    assert data["created_by"] == "creator_1"
    assert data["status"] == "draft"


__all__ = [
    "test_create_plan",
    "test_add_scene_to_plan",
    "test_add_shot_to_scene",
    "test_lock_asset_reference",
    "test_update_asset_version",
    "test_submit_for_approval",
    "test_approve_plan",
    "test_request_changes",
    "test_reject_plan",
    "test_validate_plan_consistency",
    "test_plan_to_vsdl",
    "test_plan_serialization",
]