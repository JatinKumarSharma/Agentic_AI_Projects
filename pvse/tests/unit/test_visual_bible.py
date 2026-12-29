"""Unit tests for Visual Bible."""

import pytest
from pvse.domain.visual_bible import VisualBible, ColorPalette, StyleProfile


def test_visual_bible_creation():
    """Test creating a Visual Bible."""
    bible = VisualBible(project_id="test-project")
    
    assert bible.project_id == "test-project"
    assert bible.version == "v1.0.0"
    assert bible.status == "draft"
    assert bible.bible_id is not None


def test_visual_bible_color_palette():
    """Test color palette operations."""
    bible = VisualBible()
    
    bible.color_palette.primary = {"hero_blue": "#1E3A8A"}
    bible.color_palette.secondary = {"accent_gold": "#F59E0B"}
    
    assert bible.color_palette.primary["hero_blue"] == "#1E3A8A"
    assert bible.color_palette.secondary["accent_gold"] == "#F59E0B"


def test_visual_bible_asset_registration():
    """Test registering assets in Visual Bible."""
    bible = VisualBible()
    
    bible.character_assets["arjuna"] = "asset_123:v1.2.0"
    bible.environment_assets["kurukshetra"] = "asset_456:v1.0.0"
    bible.prop_assets["bow"] = "asset_789:v1.0.0"
    
    assert bible.character_assets["arjuna"] == "asset_123:v1.2.0"
    assert bible.environment_assets["kurukshetra"] == "asset_456:v1.0.0"
    assert bible.prop_assets["bow"] == "asset_789:v1.0.0"


def test_visual_bible_serialization():
    """Test Visual Bible serialization/deserialization."""
    bible = VisualBible(project_id="test-project")
    bible.color_palette.primary = {"test": "#FF0000"}
    bible.character_assets["hero"] = "asset_1:v1.0.0"
    
    data = bible.to_dict()
    restored = VisualBible.from_dict(data)
    
    assert restored.project_id == "test-project"
    assert restored.color_palette.primary["test"] == "#FF0000"
    assert restored.character_assets["hero"] == "asset_1:v1.0.0"


def test_style_profile():
    """Test Style Profile creation."""
    bible = VisualBible()
    profile = StyleProfile(
        name="epic_mythology",
        description="Epic mythology visual style",
        visual_bible=bible,
    )
    
    assert profile.name == "epic_mythology"
    assert profile.visual_bible is bible


__all__ = [
    "test_visual_bible_creation",
    "test_visual_bible_color_palette",
    "test_visual_bible_asset_registration",
    "test_visual_bible_serialization",
    "test_style_profile",
]