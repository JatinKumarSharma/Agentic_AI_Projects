"""Unit tests for Asset Studio."""

import pytest
from pvse.domain.visual_bible import VisualBible
from pvse.domain.asset_studio import AssetStudio, AssetType, AssetStatus, RigType


@pytest.fixture
def visual_bible():
    """Create a test Visual Bible."""
    return VisualBible(project_id="test-project")


@pytest.fixture
def asset_studio(visual_bible):
    """Create an asset studio."""
    return AssetStudio(project_id="test-project", visual_bible=visual_bible)


def test_create_character(asset_studio):
    """Test creating a character asset."""
    asset = asset_studio.create_character(
        name="arjuna",
        display_name="Arjuna",
        description="Pandava prince and archer",
        created_by="artist_1",
        visual_spec={
            "body_type": "athletic",
            "skin_tone": "warm_medium",
            "hair_color": "black",
            "eye_color": "brown",
            "outfit": "pandava_armor",
        },
    )
    
    assert asset.asset_id is not None
    assert asset.name == "arjuna"
    assert asset.display_name == "Arjuna"
    assert asset.type == AssetType.CHARACTER
    assert asset.status == AssetStatus.DRAFT
    # Rig is only created if rig_spec is provided
    assert asset.rig is None
    
    # Check Visual Bible registration
    assert "arjuna" in asset_studio.visual_bible.character_assets
    assert asset.visual_bible_ref == "character:arjuna"


def test_create_character_with_rig(asset_studio):
    """Test creating a character with rig specification."""
    asset = asset_studio.create_character(
        name="krishna",
        display_name="Krishna",
        description="Divine charioteer",
        created_by="artist_1",
        visual_spec={"skin_tone": "blue", "outfit": "yellow_dhoti"},
        rig_spec={
            "rig_type": "rigged",
            "bone_hierarchy": [
                {"name": "root", "parent": None},
                {"name": "spine", "parent": "root"},
                {"name": "head", "parent": "spine"},
            ],
        },
    )
    
    assert asset.rig is not None
    assert asset.rig.rig_type == RigType.RIGGED
    assert len(asset.rig.bone_hierarchy) == 3


def test_create_environment(asset_studio):
    """Test creating an environment asset."""
    asset = asset_studio.create_environment(
        name="kurukshetra",
        display_name="Kurukshetra Battlefield",
        description="Epic battlefield at dawn",
        created_by="artist_1",
        layers=[
            {"name": "sky", "z_index": 0, "asset": "sky_dawn"},
            {"name": "mountains", "z_index": 1, "asset": "mountains_distant"},
            {"name": "battlefield", "z_index": 2, "asset": "battlefield_ground"},
            {"name": "armies", "z_index": 3, "asset": "armies_far"},
        ],
        lighting={
            "time_of_day": "dawn",
            "key_light": "sun_rising",
            "ambient": "warm_dawn",
        },
    )
    
    assert asset.type == AssetType.ENVIRONMENT
    assert "kurukshetra" in asset_studio.visual_bible.environment_assets
    assert asset.visual_spec["layers"] is not None
    assert len(asset.visual_spec["layers"]) == 4


def test_create_prop(asset_studio):
    """Test creating a prop asset."""
    asset = asset_studio.create_prop(
        name="gandiva_bow",
        display_name="Gandiva Bow",
        description="Arjuna's divine bow",
        created_by="artist_1",
        geometry={
            "format": "svg",
            "dimensions": {"width": 200, "height": 50},
        },
        materials=[
            {"name": "wood", "color": "#8B4513"},
            {"name": "string", "color": "#FFFFFF"},
        ],
    )
    
    assert asset.type == AssetType.PROP
    assert "gandiva_bow" in asset_studio.visual_bible.prop_assets
    assert asset.visual_spec["geometry"]["format"] == "svg"


def test_submit_for_approval(asset_studio):
    """Test submitting asset for approval."""
    asset = asset_studio.create_character(
        name="test_char",
        display_name="Test Character",
        description="Test",
        created_by="artist_1",
        visual_spec={},
    )
    
    result = asset_studio.submit_for_approval(asset.asset_id, "artist_1")
    
    assert result is True
    asset = asset_studio.get_asset(asset.asset_id)
    assert asset.status == AssetStatus.IN_REVIEW


def test_approve_asset(asset_studio):
    """Test approving an asset."""
    asset = asset_studio.create_character(
        name="approval_test",
        display_name="Approval Test",
        description="Test",
        created_by="artist_1",
        visual_spec={},
    )
    
    asset_studio.submit_for_approval(asset.asset_id, "artist_1")
    result = asset_studio.approve_asset(asset.asset_id, "art_director_1", "Approved")
    
    assert result is True
    asset = asset_studio.get_asset(asset.asset_id)
    assert asset.status == AssetStatus.APPROVED
    assert asset.approved_by == "art_director_1"
    
    # Check Visual Bible updated
    assert asset_studio.visual_bible.character_assets["approval_test"].endswith(":v1.0.0")


def test_create_new_version(asset_studio):
    """Test creating a new version of an asset."""
    asset = asset_studio.create_character(
        name="version_test",
        display_name="Version Test",
        description="Test",
        created_by="artist_1",
        visual_spec={"outfit": "armor_v1"},
    )
    
    asset_studio.approve_asset(asset.asset_id, "art_director_1")
    
    # Create new version
    new_asset = asset_studio.create_new_version(
        asset_id=asset.asset_id,
        version="v1.1.0",
        changes={"visual_spec": {"outfit": "armor_v2"}},
        created_by="artist_1",
    )
    
    assert new_asset.current_version == "v1.1.0"
    assert new_asset.visual_spec["outfit"] == "armor_v2"
    assert new_asset.status == AssetStatus.DRAFT
    assert new_asset.asset_id != asset.asset_id


def test_create_variant(asset_studio):
    """Test creating an asset variant."""
    asset = asset_studio.create_character(
        name="variant_base",
        display_name="Variant Base",
        description="Test",
        created_by="artist_1",
        visual_spec={"outfit": "standard"},
    )
    
    variant = asset_studio.create_variant(
        base_asset_id=asset.asset_id,
        variant_name="battle_damaged",
        description="Battle damaged version",
        differences={"visual_spec": {"outfit": "damaged_armor", "damage_marks": True}},
    )
    
    assert variant.variant_id is not None
    assert variant.name == "battle_damaged"
    assert variant.base_asset_id == asset.asset_id
    assert variant.differences["visual_spec"]["damage_marks"] is True
    
    # Check variant registered in base asset (keyed by variant_id)
    assert variant.variant_id in asset.variants
    assert asset.variants[variant.variant_id].name == "battle_damaged"


def test_get_asset(asset_studio):
    """Test getting assets by ID and name."""
    asset = asset_studio.create_character(
        name="get_test",
        display_name="Get Test",
        description="Test",
        created_by="artist_1",
        visual_spec={},
    )
    
    # Get by ID
    found = asset_studio.get_asset(asset.asset_id)
    assert found is not None
    assert found.asset_id == asset.asset_id
    
    # Get by name
    found = asset_studio.get_character("get_test")
    assert found is not None
    assert found.name == "get_test"


def test_list_assets(asset_studio):
    """Test listing assets with filters."""
    asset_studio.create_character("char_1", "Char 1", "", "a", {})
    asset_studio.create_character("char_2", "Char 2", "", "a", {})
    asset_studio.create_environment("env_1", "Env 1", "", "a", [], {})
    asset_studio.create_prop("prop_1", "Prop 1", "", "a", {}, [])
    
    all_assets = asset_studio.list_assets()
    assert len(all_assets) == 4
    
    characters = asset_studio.list_assets(AssetType.CHARACTER)
    assert len(characters) == 2
    
    environments = asset_studio.list_assets(AssetType.ENVIRONMENT)
    assert len(environments) == 1
    
    props = asset_studio.list_assets(AssetType.PROP)
    assert len(props) == 1


__all__ = [
    "test_create_character",
    "test_create_character_with_rig",
    "test_create_environment",
    "test_create_prop",
    "test_submit_for_approval",
    "test_approve_asset",
    "test_create_new_version",
    "test_create_variant",
    "test_get_asset",
    "test_list_assets",
]