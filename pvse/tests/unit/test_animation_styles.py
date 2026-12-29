"""Unit tests for the Animation Styles module."""

import pytest

from pvse.domain.animation_styles import (
    AnimationStyleType,
    StyleProperties,
    AnimationStylePreset,
    StyleLibrary,
    Character,
    CharacterFactory,
    create_builtin_presets,
    apply_style_to_visual_bible,
    AnimationStylePreset,
)


def test_animation_style_type_enum():
    """Test AnimationStyleType enum has all expected values."""
    assert AnimationStyleType.VECTOR.value == "vector"
    assert AnimationStyleType.MOTION_GRAPHICS.value == "motion_graphics"
    assert AnimationStyleType.SIMPLE.value == "simple"
    assert AnimationStyleType.FLAT.value == "flat"
    assert AnimationStyleType.CUTOUT.value == "cutout"
    assert AnimationStyleType.WHITEBOARD.value == "whiteboard"
    assert AnimationStyleType.SILHOUETTE.value == "silhouette"
    assert AnimationStyleType.LINE_ART.value == "line_art"
    assert AnimationStyleType.ISOMETRIC.value == "isometric"
    assert AnimationStyleType.CLAYMATION.value == "claymation"
    assert AnimationStyleType.PAPER.value == "paper"
    assert AnimationStyleType.POP_UP.value == "pop_up"
    assert AnimationStyleType.CEL_SHADED.value == "cel_shaded"
    assert AnimationStyleType.WATERCOLOR.value == "watercolor"
    assert AnimationStyleType.SKETCH.value == "sketch"
    assert AnimationStyleType.RETRO.value == "retro"
    assert AnimationStyleType.GLITCH.value == "glitch"
    assert AnimationStyleType.NEON.value == "neon"
    assert AnimationStyleType.ABSTRACT.value == "abstract"
    assert AnimationStyleType.PARTICLE.value == "particle"
    assert AnimationStyleType.DATA_VIZ.value == "data_viz"


def test_style_categories():
    """Test style categories grouping."""
    categories = AnimationStyleType.get_categories()
    assert "Core Vector" in categories
    assert "2D Traditional" in categories
    assert "2.5D / Hybrid" in categories
    assert "Specialized" in categories
    assert "Abstract" in categories
    
    # Check some members
    assert AnimationStyleType.VECTOR in categories["Core Vector"]
    assert AnimationStyleType.FLAT in categories["2D Traditional"]
    assert AnimationStyleType.ISOMETRIC in categories["2.5D / Hybrid"]


def test_default_renderer():
    """Test default renderer selection for styles."""
    assert AnimationStyleType.get_default_renderer(AnimationStyleType.VECTOR) == "remotion"
    assert AnimationStyleType.get_default_renderer(AnimationStyleType.ISOMETRIC) == "blender"
    assert AnimationStyleType.get_default_renderer(AnimationStyleType.WHITEBOARD) == "rive"


def test_style_properties_defaults():
    """Test StyleProperties default values."""
    props = StyleProperties()
    assert props.use_gradients is False
    assert props.use_textures is False
    assert props.color_palette_type == "flat"
    assert props.line_weight == 2.0
    assert props.line_style == "solid"
    assert props.corner_radius == 0.0
    assert props.use_shadows is False
    assert props.easing_preset == "ease_in_out"
    assert props.frame_rate == 30


def test_style_properties_serialization():
    """Test StyleProperties to/from dict."""
    props = StyleProperties(
        use_gradients=True,
        line_weight=3.0,
        line_style="dashed",
        easing_preset="spring",
    )
    data = props.to_dict()
    assert data["use_gradients"] is True
    assert data["line_weight"] == 3.0
    assert data["line_style"] == "dashed"
    assert data["easing_preset"] == "spring"
    
    restored = StyleProperties.from_dict(data)
    assert restored.use_gradients is True
    assert restored.line_weight == 3.0


def test_builtin_presets():
    """Test built-in presets creation."""
    presets = create_builtin_presets()
    assert len(presets) > 15  # Should have many presets
    
    # Check specific presets exist
    names = {p.name for p in presets}
    assert "Clean Vector" in names
    assert "Kinetic Motion Graphics" in names
    assert "Simple Flat" in names
    assert "Paper Cutout" in names
    assert "Whiteboard Animation" in names
    assert "Silhouette" in names
    assert "Ink Line Art" in names
    assert "Isometric 2.5D" in names
    assert "Claymation" in names
    assert "Cel Shaded (Anime)" in names
    assert "Watercolor" in names
    assert "Pencil Sketch" in names
    assert "Retro Pixel" in names
    assert "Digital Glitch" in names
    assert "Neon Cyberpunk" in names
    assert "Abstract Geometric" in names
    assert "Particle System" in names
    assert "Data Visualization" in names


def test_style_library():
    """Test StyleLibrary functionality."""
    library = StyleLibrary()
    
    # Check built-in presets loaded
    assert len(library.presets) >= len(create_builtin_presets())
    
    # Test get by name
    clean = library.get_preset_by_name("Clean Vector")
    assert clean is not None
    assert clean.style_type == AnimationStyleType.VECTOR
    
    # Test filtering by style type
    vector_presets = library.list_presets(style_type=AnimationStyleType.VECTOR)
    assert all(p.style_type == AnimationStyleType.VECTOR for p in vector_presets)
    
    # Test filtering by tag
    cutout_presets = library.list_presets(tag="paper")
    assert all("paper" in p.tags for p in cutout_presets)
    
    # Test categories
    categories = library.get_categories()
    assert "Core Vector" in categories
    assert "2D Traditional" in categories
    
    # Test add custom preset
    custom = AnimationStylePreset(
        name="Custom Style",
        description="My custom style",
        style_type=AnimationStyleType.VECTOR,
        created_by="test_user",
    )
    library.add_preset(custom)
    assert library.get_preset(custom.preset_id) is not None


def test_character_creation():
    """Test Character model."""
    char = Character(
        project_id="proj-1",
        name="hero",
        display_name="Hero",
        base_color="#FF0000",
        character_type="humanoid",
        body_type="standard",
    )
    assert char.character_id is not None
    assert char.name == "hero"
    assert char.display_name == "Hero"
    assert char.base_color == "#FF0000"
    assert char.character_type == "humanoid"
    assert char.body_type == "standard"
    assert char.rig_type == "simple"
    assert char.default_state == "idle"
    assert "idle" in char.available_states
    assert "speak" in char.available_states


def test_character_serialization():
    """Test Character to/from dict."""
    char = Character(
        project_id="proj-1",
        name="hero",
        display_name="Hero",
        base_color="#FF0000",
        style_preset_id="preset-123",
        tags=["hero", "main"],
    )
    data = char.to_dict()
    assert data["name"] == "hero"
    assert data["style_preset_id"] == "preset-123"
    assert "hero" in data["tags"]
    
    restored = Character.from_dict(data)
    assert restored.name == "hero"
    assert restored.style_preset_id == "preset-123"


def test_character_factory():
    """Test CharacterFactory creates styled characters."""
    library = StyleLibrary()
    factory = CharacterFactory(library)
    
    # Get a preset
    preset = library.get_preset_by_name("Clean Vector")
    assert preset is not None
    
    # Create character
    char = factory.create_character(
        project_id="proj-1",
        name="hero",
        display_name="Hero",
        style_preset=preset,
        character_type="humanoid",
        body_type="standard",
        base_color="#FF0000",
        created_by="test_user",
    )
    
    assert char.name == "hero"
    assert char.display_name == "Hero"
    assert char.style_preset_id == preset.preset_id
    assert char.base_color == "#FF0000"
    assert "vector" in char.tags
    assert char.rig_type == "simple"  # Clean Vector doesn't require rigged


def test_character_factory_recommendations():
    """Test preset recommendations for character types."""
    library = StyleLibrary()
    factory = CharacterFactory(library)
    
    # Humanoid should recommend rigged styles
    recs = factory.get_recommended_presets("humanoid", "standard")
    assert len(recs) > 0
    
    # Abstract should recommend non-rigged
    recs = factory.get_recommended_presets("abstract", "standard")
    assert len(recs) > 0


def test_character_with_style_override():
    """Test character with style override."""
    library = StyleLibrary()
    factory = CharacterFactory(library)
    preset = library.get_preset_by_name("Clean Vector")
    
    char = factory.create_character(
        project_id="proj-1",
        name="hero",
        display_name="Hero",
        style_preset=preset,
        base_color="#FF0000",
    )
    
    # Apply override
    override = StyleProperties(
        line_weight=5.0,
        line_style="dashed",
        easing_preset="spring",
    )
    char.style_override = override
    
    # Use the same library instance to get the preset
    effective = char.get_effective_style(library)
    assert effective.line_weight == 5.0
    assert effective.line_style == "dashed"
    assert effective.easing_preset == "spring"
    # Base properties preserved
    assert effective.color_palette_type == "flat"


def test_apply_style_to_visual_bible():
    """Test applying style preset to Visual Bible."""
    from pvse.domain.visual_bible import VisualBible, ColorPalette, TypographySpec, StrokeSpec, EasingSpec
    
    bible = VisualBible(project_id="test")
    preset = AnimationStylePreset(
        name="Test Style",
        description="Test",
        style_type=AnimationStyleType.VECTOR,
        properties=StyleProperties(
            line_weight=3.0,
            line_style="dashed",
            easing_preset="spring",
        ),
        color_palette_override={"primary": {"hero_red": "#FF0000"}, "secondary": {"accent_green": "#00FF00"}},
    )
    
    apply_style_to_visual_bible(bible, preset)
    
    # Check color palette override applied
    assert bible.color_palette.primary.get("hero_red") == "#FF0000"
    assert bible.color_palette.secondary.get("accent_green") == "#00FF00"
    
    # Check stroke update
    assert bible.strokes.weights["default"] == 3.0
    assert bible.strokes.dash_patterns["default"] == [5, 5]
    
    # Check easing
    assert "style_default" in bible.easing.presets
    
    # Check camera grammar
    assert "style_preferred" in bible.camera_grammar.shot_types
    assert "style_preferred" in bible.camera_grammar.movement_rules
    
    # Check change log
    assert len(bible.change_log) == 1
    assert bible.change_log[0]["action"] == "apply_style"


def test_preset_with_specific_style_properties():
    """Test presets have correct style-specific properties."""
    presets = create_builtin_presets()
    preset_map = {p.name: p for p in presets}
    
    # Paper Cutout - should have paper texture
    cutout = preset_map["Paper Cutout"]
    assert cutout.properties.texture_overlay == "paper"
    assert cutout.properties.grain_amount > 0
    assert cutout.properties.line_boil is True
    
    # Whiteboard - should have whiteboard texture and line boil
    whiteboard = preset_map["Whiteboard Animation"]
    assert whiteboard.properties.texture_overlay == "whiteboard"
    assert whiteboard.properties.line_style == "sketchy"
    assert whiteboard.properties.line_boil is True
    
    # Silhouette - no lines, monochrome
    sil = preset_map["Silhouette"]
    assert sil.properties.line_weight == 0.0
    assert sil.properties.line_style == "none"
    
    # Isometric - prefers 3D
    iso = preset_map["Isometric 2.5D"]
    assert iso.properties.prefer_3d is True
    assert iso.properties.use_meshes is True
    
    # Claymation - squash & stretch
    clay = preset_map["Claymation"]
    assert clay.properties.use_squash_stretch is True
    assert clay.properties.use_smear_frames is True
    assert clay.properties.easing_preset == "bounce"
    
    # Neon - glow shadows
    neon = preset_map["Neon Cyberpunk"]
    assert neon.properties.shadow_style == "glow"
    assert neon.properties.vignette is True
    
    # Data Viz - categorical colors
    dv = preset_map["Data Visualization"]
    assert dv.properties.color_palette_type == "categorical"


def test_style_library_export_import():
    """Test StyleLibrary export/import round-trip."""
    library = StyleLibrary(name="Test Library")
    custom = AnimationStylePreset(
        name="Custom Export Test",
        description="Test export",
        style_type=AnimationStyleType.VECTOR,
        created_by="test_user",
    )
    library.add_preset(custom)
    
    exported = library.export_library()
    assert exported["name"] == "Test Library"
    assert "presets" in exported
    assert custom.preset_id in exported["presets"]
    
    # Import
    imported = StyleLibrary.import_library(exported)
    assert imported.name == "Test Library"
    assert len(imported.presets) == len(library.presets)
    assert custom.preset_id in imported.presets


def test_character_factory_create_from_template():
    """Test creating character from template."""
    library = StyleLibrary()
    factory = CharacterFactory(library)
    
    char = factory.create_from_template(
        project_id="proj-1",
        template_name="Hero",
        style_preset_name="Clean Vector",
        customizations={
            "base_color": "#FF5500",
            "body_type": "chibi",
        }
    )
    
    assert char.name == "hero"
    assert char.display_name == "Hero"
    assert char.base_color == "#FF5500"
    assert char.body_type == "chibi"
    assert char.style_preset_id is not None


def test_builtin_presets_count():
    """Test we have a good number of built-in presets."""
    presets = create_builtin_presets()
    # Should have at least 20 presets covering all categories
    assert len(presets) >= 20
    
    # All categories represented
    style_types = {p.style_type for p in presets}
    categories = AnimationStyleType.get_categories()
    for cat_styles in categories.values():
        assert any(s in style_types for s in cat_styles)


def test_animation_style_preset_serialization():
    """Test AnimationStylePreset to/from dict."""
    preset = AnimationStylePreset(
        name="Test Preset",
        description="Test",
        style_type=AnimationStyleType.VECTOR,
        properties=StyleProperties(line_weight=3.0, easing_preset="spring"),
        tags=["test", "vector"],
    )
    
    data = preset.to_dict()
    assert data["name"] == "Test Preset"
    assert data["style_type"] == "vector"
    assert data["properties"]["line_weight"] == 3.0
    assert "test" in data["tags"]
    
    restored = AnimationStylePreset.from_dict(data)
    assert restored.name == "Test Preset"
    assert restored.style_type == AnimationStyleType.VECTOR
    assert restored.properties.line_weight == 3.0


__all__ = [
    "test_animation_style_type_enum",
    "test_style_categories",
    "test_default_renderer",
    "test_style_properties_defaults",
    "test_style_properties_serialization",
    "test_builtin_presets",
    "test_style_library",
    "test_character_creation",
    "test_character_serialization",
    "test_character_factory",
    "test_character_factory_recommendations",
    "test_character_with_style_override",
    "test_apply_style_to_visual_bible",
    "test_preset_with_specific_style_properties",
    "test_style_library_export_import",
    "test_character_factory_create_from_template",
    "test_builtin_presets_count",
    "test_animation_style_preset_serialization",
]
