"""Unit tests for Consistency Validator."""

import pytest
from pvse.domain.visual_bible import VisualBible
from pvse.domain.consistency_validator import ConsistencyValidator


@pytest.fixture
def visual_bible():
    """Create a test Visual Bible."""
    bible = VisualBible(project_id="test-project")
    bible.color_palette.primary = {"hero_blue": "#1E3A8A"}
    bible.color_palette.secondary = {"accent_gold": "#F59E0B"}
    bible.character_assets["arjuna"] = "asset_123:v1.2.0"
    bible.environment_assets["kurukshetra"] = "asset_456:v1.0.0"
    bible.camera_grammar.movement_rules = {"allowed": ["static", "push_in", "pan"]}
    return bible


def test_consistency_validator_creation(visual_bible):
    """Test creating a consistency validator."""
    validator = ConsistencyValidator(visual_bible)
    assert validator.visual_bible is visual_bible


def test_asset_version_consistency(visual_bible):
    """Test asset version consistency validation."""
    validator = ConsistencyValidator(visual_bible)
    
    # Scene with correct asset version
    scene_doc = {
        "scene_id": "scene_1",
        "shots": [{
            "shot_id": "shot_1",
            "layers": [{
                "layer_id": "arjuna_layer",
                "asset_ref": {
                    "asset_id": "asset_123",
                    "version": "v1.2.0",  # Matches Visual Bible
                },
            }],
        }],
    }
    
    report = validator.validate_scene(scene_doc)
    assert not report.has_errors


def test_asset_version_mismatch(visual_bible):
    """Test asset version mismatch detection."""
    validator = ConsistencyValidator(visual_bible)
    
    # Scene with wrong asset version
    scene_doc = {
        "scene_id": "scene_1",
        "shots": [{
            "shot_id": "shot_1",
            "layers": [{
                "layer_id": "arjuna_layer",
                "asset_ref": {
                    "asset_id": "asset_123",
                    "version": "v1.0.0",  # Wrong version!
                },
            }],
        }],
    }
    
    report = validator.validate_scene(scene_doc)
    assert report.has_errors
    assert any(i.code == "CON-001" for i in report.issues)


def test_same_asset_different_versions_in_scene(visual_bible):
    """Test detection of same asset with different versions in same scene."""
    validator = ConsistencyValidator(visual_bible)
    
    scene_doc = {
        "scene_id": "scene_1",
        "shots": [
            {
                "shot_id": "shot_1",
                "layers": [{
                    "layer_id": "arjuna_1",
                    "asset_ref": {"asset_id": "asset_123", "version": "v1.2.0"},
                }],
            },
            {
                "shot_id": "shot_2",
                "layers": [{
                    "layer_id": "arjuna_2",
                    "asset_ref": {"asset_id": "asset_123", "version": "v1.0.0"},  # Different version!
                }],
            },
        ],
    }
    
    report = validator.validate_scene(scene_doc)
    assert report.has_errors
    assert any(i.code == "CON-040" for i in report.issues)


def test_camera_grammar_validation(visual_bible):
    """Test camera grammar validation."""
    validator = ConsistencyValidator(visual_bible)
    
    scene_doc = {
        "scene_id": "scene_1",
        "shots": [{
            "shot_id": "shot_1",
            "camera": {
                "movement": {"type": "invalid_movement"},  # Not in allowed list
            },
            "layers": [],
        }],
    }
    
    report = validator.validate_scene(scene_doc)
    assert report.has_errors
    assert any(i.code == "CON-030" for i in report.issues)


def test_allowed_camera_movement(visual_bible):
    """Test allowed camera movement passes."""
    validator = ConsistencyValidator(visual_bible)
    
    scene_doc = {
        "scene_id": "scene_1",
        "shots": [{
            "shot_id": "shot_1",
            "camera": {"movement": {"type": "push_in"}},  # Allowed
            "layers": [],
        }],
    }
    
    report = validator.validate_scene(scene_doc)
    assert not report.has_errors


__all__ = [
    "test_consistency_validator_creation",
    "test_asset_version_consistency",
    "test_asset_version_mismatch",
    "test_same_asset_different_versions_in_scene",
    "test_camera_grammar_validation",
    "test_allowed_camera_movement",
]