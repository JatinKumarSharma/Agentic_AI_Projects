"""Unit tests for Script Analyzer."""

import pytest
from pvse.domain.script_analyzer import ScriptAnalyzer, ScriptElementType, VisualElementType


@pytest.fixture
def script_analyzer():
    """Create a script analyzer."""
    return ScriptAnalyzer()


def test_parse_scene_heading(script_analyzer):
    """Test parsing scene headings."""
    script = "INT. KURUKSHETRA BATTLEFIELD - DAY"
    elements = script_analyzer.analyze_script(script)
    
    assert len(elements) == 1
    assert elements[0].type == ScriptElementType.SCENE_HEADING
    assert elements[0].text == "INT. KURUKSHETRA BATTLEFIELD - DAY"


def test_parse_character(script_analyzer):
    """Test parsing character names."""
    script = "ARJUNA"
    elements = script_analyzer.analyze_script(script)
    
    assert len(elements) == 1
    assert elements[0].type == ScriptElementType.CHARACTER
    assert elements[0].character_name == "ARJUNA"


def test_parse_dialogue(script_analyzer):
    """Test parsing dialogue."""
    script = "ARJUNA\nI cannot fight my own kin."
    elements = script_analyzer.analyze_script(script)
    
    assert len(elements) == 2
    assert elements[0].type == ScriptElementType.CHARACTER
    assert elements[1].type == ScriptElementType.ACTION  # Dialogue is parsed as ACTION
    assert elements[1].text == "I cannot fight my own kin."


def test_parse_parenthetical(script_analyzer):
    """Test parsing parentheticals."""
    script = "(whispering)"
    elements = script_analyzer.analyze_script(script)
    
    assert len(elements) == 1
    assert elements[0].type == ScriptElementType.PARENTHETICAL
    assert elements[0].text == "(whispering)"


def test_parse_transition(script_analyzer):
    """Test parsing transitions."""
    script = "CUT TO:"
    elements = script_analyzer.analyze_script(script)
    
    assert len(elements) == 1
    assert elements[0].type == ScriptElementType.TRANSITION
    assert elements[0].text == "CUT TO:"


def test_parse_action(script_analyzer):
    """Test parsing action descriptions."""
    script = "Arjuna drops his bow. His hands tremble."
    elements = script_analyzer.analyze_script(script)
    
    assert len(elements) == 1
    assert elements[0].type == ScriptElementType.ACTION
    assert elements[0].text == "Arjuna drops his bow. His hands tremble."


def test_full_script_parsing(script_analyzer):
    """Test parsing a complete script excerpt."""
    script = """
INT. KURUKSHETRA BATTLEFIELD - DAY

ARJUNA
I cannot fight my own kin.

KRISHNA
You must fulfill your duty.

CUT TO:
"""
    elements = script_analyzer.analyze_script(script)
    
    assert len(elements) >= 4
    types = [e.type for e in elements]
    assert ScriptElementType.SCENE_HEADING in types
    assert ScriptElementType.CHARACTER in types
    assert ScriptElementType.ACTION in types  # Dialogue parsed as ACTION
    assert ScriptElementType.TRANSITION in types


def test_create_visual_plan(script_analyzer):
    """Test creating a visual plan from script elements."""
    script = """
INT. KURUKSHETRA BATTLEFIELD - DAY

ARJUNA
I cannot fight.

KRISHNA
You must fight.
"""
    elements = script_analyzer.analyze_script(script)
    plan = script_analyzer.create_visual_plan(elements, scene_number=1)
    
    assert plan.scene_number == 1
    assert len(plan.script_elements) > 0
    assert len(plan.visual_mappings) > 0
    assert len(plan.visual_elements) > 0
    assert len(plan.shot_breakdown) > 0


def test_visual_plan_elements(script_analyzer):
    """Test that visual plan contains expected element types."""
    script = """
INT. BATTLEFIELD - DAY

ARJUNA
I cannot fight.

KRISHNA
Do your duty.
"""
    elements = script_analyzer.analyze_script(script)
    plan = script_analyzer.create_visual_plan(elements, scene_number=1)
    
    # Should have environment, characters, camera, etc.
    element_types = [e.type for e in plan.visual_elements]
    assert VisualElementType.ENVIRONMENT in element_types
    assert VisualElementType.CHARACTER in element_types
    assert VisualElementType.CAMERA in element_types
    assert VisualElementType.LIGHTING in element_types


def test_shot_breakdown(script_analyzer):
    """Test shot breakdown generation."""
    script = """
INT. BATTLEFIELD - DAY

ARJUNA
I cannot fight.

KRISHNA
Do your duty.
"""
    elements = script_analyzer.analyze_script(script)
    plan = script_analyzer.create_visual_plan(elements, scene_number=1)
    
    assert len(plan.shot_breakdown) > 0
    
    for shot in plan.shot_breakdown:
        assert shot.shot_number > 0
        assert shot.description
        assert shot.camera
        assert shot.duration_frames > 0


__all__ = [
    "test_parse_scene_heading",
    "test_parse_character",
    "test_parse_dialogue",
    "test_parse_parenthetical",
    "test_parse_transition",
    "test_parse_action",
    "test_full_script_parsing",
    "test_create_visual_plan",
    "test_visual_plan_elements",
    "test_shot_breakdown",
]