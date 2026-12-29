"""Unit tests for the Remotion TSX composition generator."""

from pvse.renderer.remotion.compiler import RemotionTSXCompiler


def _props():
    return {
        "scene_id": "scene-c-001",
        "duration_frames": 120,
        "frame_rate": 30,
        "canvas": {"width": 1920, "height": 1080, "background_color": "#F6F1E7"},
        "shots": [
            {
                "shot_id": "shot_1",
                "start_frame": 0,
                "end_frame": 120,
                "camera": {"type": "perspective"},
                "layers": [
                    {"layer_id": "layer_a", "asset_path": "/assets/a.svg"},
                    {"layer_id": "layer_b", "asset_path": "/assets/b.svg"},
                ],
            }
        ],
    }


def test_generates_valid_tsx_source():
    source = RemotionTSXCompiler().generate_composition(_props())
    assert "remotion" in source
    assert "<Composition" in source
    assert "</Composition>" in source
    assert "Sequence" in source
    assert 'id="scene-c-001"' in source
    assert "scene_c_001Composition" in source
    assert "1920" in source and "1080" in source
    assert "durationInFrames={120}" in source
    assert "fps={30}" in source


def test_generates_shot_comments_for_every_shot():
    source = RemotionTSXCompiler().generate_composition(_props())
    assert "/* Shot shot_1 */" in source


def test_empty_props_use_defaults():
    source = RemotionTSXCompiler().generate_composition({})
    assert "durationInFrames={0}" in source
    assert "1920" in source
