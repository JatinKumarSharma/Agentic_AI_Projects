"""Unit tests for the Storyboard Generator (AI-assisted storyboard generation)."""

import pytest

from pvse.domain.visual_bible import VisualBible
from pvse.domain.script_analyzer import ScriptAnalyzer
from pvse.domain.consistency_validator import ConsistencyValidator
from pvse.domain.approval_workflow import ApprovalWorkflow
from pvse.domain.storyboard_planner import StoryboardPlanner
from pvse.domain.storyboard_generator import StoryboardGenerator

SCRIPT = """
INT. KURUKSHETRA - DAY

ARJUNA
I cannot fight.

KRISHNA
You must fulfill your duty.
"""


@pytest.fixture
def visual_bible():
    bible = VisualBible(project_id="test-project")
    bible.character_assets["arjuna"] = "asset_1:v1.0.0"
    bible.environment_assets["kurukshetra"] = "asset_2:v1.0.0"
    bible.camera_grammar.movement_rules = {"allowed": ["static", "slow_push_in", "follow"]}
    return bible


@pytest.fixture
def generator(visual_bible):
    return StoryboardGenerator(
        script_analyzer=ScriptAnalyzer(),
        visual_bible=visual_bible,
        consistency_validator=ConsistencyValidator(visual_bible),
    )


@pytest.fixture
def generator_with_approval(visual_bible):
    return StoryboardGenerator(
        script_analyzer=ScriptAnalyzer(),
        visual_bible=visual_bible,
        consistency_validator=ConsistencyValidator(visual_bible),
        approval_workflow=ApprovalWorkflow(project_id="test-project"),
    )


def test_generate_creates_plan(generator):
    plan = generator.generate(project_id="test-project", script_text=SCRIPT, created_by="ai")
    assert plan.project_id == "test-project"
    assert plan.status.value == "draft"
    assert plan.created_by == "ai"
    assert plan.consistency_report is not None


def test_generate_creates_scene_from_script(generator):
    plan = generator.generate(project_id="test-project", script_text=SCRIPT)
    assert len(plan.scenes) == 1
    scene = plan.scenes[0]
    # Scene title comes from the script scene heading
    assert scene.title == "INT. KURUKSHETRA - DAY"
    # Traceability: scene records source script elements
    assert len(scene.source_script_elements) > 0


def test_generate_creates_shots(generator):
    plan = generator.generate(project_id="test-project", script_text=SCRIPT)
    scene = plan.scenes[0]
    assert len(scene.shots) > 0
    # At least establishing + character shots + action shots
    descriptions = [s.description for s in scene.shots]
    assert any("Establishing" in d for d in descriptions)
    # Camera movement is normalized to a dict with 'type'
    for shot in scene.shots:
        assert isinstance(shot.camera.get("movement"), dict)
        assert "type" in shot.camera["movement"]


def test_asset_versions_locked_from_visual_bible(generator):
    plan = generator.generate(project_id="test-project", script_text=SCRIPT)
    scene = plan.scenes[0]
    refs = {r["asset_id"]: r for r in scene.asset_references}
    assert "asset_1" in refs
    assert refs["asset_1"]["version"] == "v1.0.0"
    assert refs["asset_1"]["role"] == "character"
    assert "asset_2" in refs
    assert refs["asset_2"]["version"] == "v1.0.0"
    assert refs["asset_2"]["role"] == "environment"
    # Layers reference locked versions
    layer_refs = set()
    for shot in scene.shots:
        for layer in shot.layers:
            if layer["asset_ref"]:
                layer_refs.add((layer["asset_ref"]["asset_id"], layer["asset_ref"]["version"]))
    assert ("asset_1", "v1.0.0") in layer_refs
    assert ("asset_2", "v1.0.0") in layer_refs


def test_traceability_shot_source_elements(generator):
    plan = generator.generate(project_id="test-project", script_text=SCRIPT)
    scene = plan.scenes[0]
    # At least the establishing shot traces back to the scene heading element
    with_sources = [s for s in scene.shots if len(s.source_script_elements) > 0]
    assert len(with_sources) > 0
    for shot in with_sources:
        assert len(shot.source_script_elements) > 0


def test_generated_plan_passes_consistency(generator):
    plan = generator.generate(project_id="test-project", script_text=SCRIPT)
    report = plan.consistency_report
    assert report is not None
    assert report["has_errors"] is False
    assert report["error_count"] == 0


def test_shot_confidence_set(generator):
    plan = generator.generate(project_id="test-project", script_text=SCRIPT)
    scene = plan.scenes[0]
    # Establishing shot derives from the scene heading mapping (confidence 0.9)
    establishing = next(s for s in scene.shots if s.camera.get("type") == "establishing")
    assert establishing.confidence == 0.9


def test_approval_request_created(generator_with_approval):
    plan = generator_with_approval.generate(project_id="test-project", script_text=SCRIPT)
    assert plan.approval_request_id is not None
    aw = generator_with_approval.approval_workflow
    assert aw is not None
    requests = [r for r in aw.pending_requests if r.request_id == plan.approval_request_id]
    assert len(requests) == 1
    request = requests[0]
    assert request.object_type == "storyboard_plan"
    assert request.status.value == "pending"


def test_wrong_asset_version_fails_consistency(visual_bible):
    """A scene that references a wrong asset version must fail consistency."""
    planner = StoryboardPlanner(consistency_validator=ConsistencyValidator(visual_bible))
    plan = planner.create_plan(project_id="test-project", title="T")
    scene = planner.add_scene_to_plan(
        plan_id=plan.plan_id,
        scene_number=1,
        title="S",
        description="d",
        duration_frames=90,
    )
    planner.add_shot_to_scene(
        plan_id=plan.plan_id,
        scene_id=scene.scene_id,
        shot_number=1,
        description="Establishing shot",
        duration_frames=90,
        camera={"type": "establishing", "movement": {"type": "static"}},
        layers=[{"layer_id": "layer_0", "asset_ref": {"asset_id": "asset_1", "version": "v9.9.9"}, "z_index": 0}],
    )
    report = planner.validate_plan_consistency(plan.plan_id)
    assert report["has_errors"] is True
    codes = [i["code"] for i in report["issues"]]
    assert "CON-001" in codes


def test_scene_vsdl_includes_shot_type(generator):
    plan = generator.generate(project_id="test-project", script_text=SCRIPT)
    scene = plan.scenes[0]
    vsdl = scene.to_vsdl_document()
    assert len(vsdl["shots"]) == len(scene.shots)
    for shot_vsdl in vsdl["shots"]:
        assert "type" in shot_vsdl
        # Frames are contiguous
        assert shot_vsdl["end_frame"] > shot_vsdl["start_frame"]


__all__ = [
    "test_generate_creates_plan",
    "test_generate_creates_scene_from_script",
    "test_generate_creates_shots",
    "test_asset_versions_locked_from_visual_bible",
    "test_traceability_shot_source_elements",
    "test_generated_plan_passes_consistency",
    "test_shot_confidence_set",
    "test_approval_request_created",
    "test_wrong_asset_version_fails_consistency",
    "test_scene_vsdl_includes_shot_type",
]
