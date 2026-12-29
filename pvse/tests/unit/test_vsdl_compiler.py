"""Unit tests for VSDL compiler."""

from pvse.domain.vsdl.compiler import VsdlCompiler


def _sample_scene():
    return {
        "schema_version": "1.0.0",
        "project_id": "proj_c",
        "scene_id": "scene_c_001",
        "canvas": {"width": 1920, "height": 1080, "frame_rate": 30},
        "duration_frames": 120,
        "shots": [
            {
                "shot_id": "shot_1",
                "start_frame": 0,
                "end_frame": 120,
                "camera": {"type": "perspective", "field_of_view": 45.0},
                "layers": [
                    {
                        "layer_id": "layer_a",
                        "asset_ref": {
                            "asset_id": "asset_a",
                            "version": "v1.0.0",
                        },
                        "z_index": 1,
                    },
                    {
                        "layer_id": "layer_b",
                        "asset_ref": {
                            "asset_id": "asset_missing",
                            "version": "v1.0.0",
                        },
                        "animations": [
                            {
                                "property": "opacity",
                                "keyframes": [
                                    {"frame": 0, "value": 0.0},
                                    {"frame": 30, "value": 1.0},
                                ],
                            }
                        ],
                    },
                ],
            }
        ],
        "audio_cues": [{"asset_id": "audio_1", "start_frame": 0, "duration_frames": 120}],
    }


def _resolver(asset_id, version):
    if asset_id == "asset_missing":
        raise KeyError(asset_id)
    return f"/assets/{asset_id}-{version}.svg"


def _compile():
    class MockRegistry:
        pass

    return VsdlCompiler(MockRegistry(), renderer_version="1.2.3").compile(
        _sample_scene(), _resolver
    )


def test_compiler_resolves_assets_and_warns_on_missing():
    result = _compile()
    assert result.remotion_props["shots"][0]["layers"][0]["asset_path"] == (
        "/assets/asset_a-v1.0.0.svg"
    )
    assert result.remotion_props["shots"][0]["layers"][1]["asset_path"] == ""
    assert result.warnings == ["Asset asset_missing:v1.0.0 not found in registry"]


def test_compile_result_roundtrip():
    result = _compile()
    d = result.to_dict()
    assert set(d) == {"remotion_props", "input_hash", "render_manifest", "warnings"}
    assert d["remotion_props"] == result.remotion_props


def test_compiler_hash_is_deterministic_and_sensitive():
    first = _compile()
    second = _compile()
    assert first.input_hash == second.input_hash
    assert first.input_hash.startswith("sha256:")

    changed = _sample_scene()
    changed["duration_frames"] = 90
    class MockRegistry:
        pass
    other = VsdlCompiler(MockRegistry()).compile(changed, _resolver)
    assert other.input_hash != first.input_hash


def test_compiler_manifest_counts():
    result = _compile()
    m = result.render_manifest
    assert m["scene_id"] == "scene_c_001"
    assert m["duration_frames"] == 120
    assert m["frame_rate"] == 30
    assert m["asset_count"] == 1
    assert m["shot_count"] == 1
    assert m["renderer"] == "remotion"
    assert m["renderer_version"] == "1.2.3"


def test_compiler_props_structure():
    props = _compile().remotion_props
    assert props["duration_frames"] == 120
    assert props["frame_rate"] == 30
    assert props["canvas"]["width"] == 1920
    assert props["canvas"]["background_color"] == "#000000"
    assert props["audio_cues"][0]["asset_id"] == "audio_1"

    layer_a = props["shots"][0]["layers"][0]
    assert layer_a["layer_id"] == "layer_a"
    assert layer_a["z_index"] == 1
    assert layer_a["opacity"] == 1.0
    assert layer_a["visible"] is True

    layer_b = props["shots"][0]["layers"][1]
    assert layer_b["animations"][0]["property"] == "opacity"

    camera = props["shots"][0]["camera"]
    assert camera["type"] == "perspective"
    assert camera["field_of_view"] == 45.0


def test_compiler_empty_scene_defaults():
    class MockRegistry:
        pass

    doc = {"schema_version": "1.0.0", "scene_id": "s", "canvas": {}, "shots": []}
    result = VsdlCompiler(MockRegistry()).compile(doc, _resolver)
    assert result.render_manifest["frame_rate"] == 30
    assert result.remotion_props["shots"] == []
    assert result.remotion_props["canvas"]["width"] == 1920


def test_cache_key_deterministic():
    """Test that cache key computation is deterministic."""
    from pvse.renderer.cache import compute_cache_key

    doc = {"test": "data"}
    key1 = compute_cache_key(doc, "checksums", "remotion", "1.0.0", "preview")
    key2 = compute_cache_key(doc, "checksums", "remotion", "1.0.0", "preview")
    assert key1 == key2
    assert key1.startswith("sha256:")


def test_cache_key_changes_with_input():
    """Test that different inputs produce different cache keys."""
    from pvse.renderer.cache import compute_cache_key

    key1 = compute_cache_key({"a": 1}, "cs", "remotion", "1.0.0", "preview")
    key2 = compute_cache_key({"a": 2}, "cs", "remotion", "1.0.0", "preview")
    assert key1 != key2