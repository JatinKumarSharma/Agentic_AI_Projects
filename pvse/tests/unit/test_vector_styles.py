"""Tests for vector animation style presets and per-scene style rules."""

from __future__ import annotations

from pathlib import Path

import pytest

from pvse.domain.animation_styles import AnimationStyleType, create_builtin_presets
from pvse.line.providers import run_single_assisted
from pvse.line.runner import LineEngine
from pvse.line.station import StationContext
from pvse.production import design, vector_styles
from pvse.production.models import ProductionRequest, SceneSpec, SceneStyleRule, Script
from pvse.production.vector_line import (
    QUESTIONS,
    PlanStation,
    VectorBrief,
    build_vector_line,
)

IDEA = (
    "How tides work and why the moon matters. The moon pulls the ocean toward it, "
    "and the Earth rotates beneath that bulge, giving most coasts two tides a day."
)


def _luminance(color: str) -> float:
    value = color.lstrip("#")
    channels = [int(value[i : i + 2], 16) / 255 for i in (0, 2, 4)]

    def linear(channel: float) -> float:
        return channel / 12.92 if channel <= 0.03928 else ((channel + 0.055) / 1.055) ** 2.4

    red, green, blue = (linear(channel) for channel in channels)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def _contrast(foreground: str, background: str) -> float:
    lighter = max(_luminance(foreground), _luminance(background))
    darker = min(_luminance(foreground), _luminance(background))
    return (lighter + 0.05) / (darker + 0.05)


def _scene(index: int, text: str = "A calm sea at sunrise") -> SceneSpec:
    return SceneSpec(
        index=index,
        title=text,
        on_screen_text=text,
        narration=f"{text} and more about the topic.",
        duration_seconds=2.0,
        motif="rings",
    )


def fake_render(props: dict, workspace: Path, output: Path) -> Path:
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(b"fake-mp4" * 200)
    return output


def test_catalog_lists_every_builtin_vector_preset():
    builtin = {
        getattr(preset.style_type, "value", str(preset.style_type)): preset.name
        for preset in create_builtin_presets()
    }
    assert set(vector_styles.VECTOR_STYLE_IDS) == set(builtin)
    assert len(vector_styles.VECTOR_STYLE_IDS) == len(AnimationStyleType) == 26
    for style_id, name in builtin.items():
        assert vector_styles.VECTOR_STYLES[style_id].label == name
    payload = vector_styles.presets_payload()
    assert len(payload["styles"]) == 26
    assert {item["id"] for item in payload["styles"]} == set(builtin)
    assert [kind["id"] for kind in payload["scene_kinds"]] == [
        "any",
        "opening",
        "data",
        "climax",
        "explainer",
        "ending",
    ]


@pytest.mark.parametrize("style_id", list(vector_styles.VECTOR_STYLE_IDS))
def test_every_preset_palette_is_legible(style_id):
    palette = vector_styles.VECTOR_STYLES[style_id].palette
    for background in ("bg_top", "bg_bottom"):
        assert _contrast(palette["ink"], palette[background]) >= 7.0
        assert _contrast(palette["muted"], palette[background]) >= 4.5
        assert _contrast(palette["accent"], palette[background]) >= 3.0
    assert _contrast(design.SUBTITLE_INK, palette["plate"]) >= 7.0


def test_presets_have_distinct_backgrounds():
    backgrounds = {preset.palette["bg_top"] for preset in vector_styles.VECTOR_STYLES.values()}
    assert len(backgrounds) >= 18


def test_scene_kind_for_uses_position_and_text():
    scenes = [
        _scene(0, "The first scene"),
        _scene(1, "Half the ocean rises"),
        _scene(2, "A storm suddenly breaks the calm"),
        _scene(3, "The moon pulls water"),
        _scene(4, "The last scene"),
    ]
    kinds = [vector_styles.scene_kind_for(scene, i, len(scenes)) for i, scene in enumerate(scenes)]
    assert kinds == ["opening", "data", "climax", "explainer", "ending"]


def test_resolve_styles_without_rules_cycles_selected_styles():
    scenes = [_scene(i) for i in range(5)]
    assert vector_styles.resolve_scene_styles(scenes, ["neon", "retro"], []) == [
        "neon",
        "retro",
        "neon",
        "retro",
        "neon",
    ]


def test_resolve_styles_honours_scene_kind_keywords_and_catch_all():
    scenes = [
        _scene(0, "The opening hook"),
        _scene(1, "Half the ocean rises and 70 percent of the tide"),
        _scene(2, "A storm suddenly breaks the calm"),
        _scene(3, "The moon pulls water"),
        _scene(4, "The closing line"),
    ]
    rules = [
        SceneStyleRule(style="neon", scene_kind="opening"),
        SceneStyleRule(style="glitch", scene_kind="climax"),
        SceneStyleRule(style="watercolor", scene_kind="any", keywords=["Moon"]),
        SceneStyleRule(style="vector", scene_kind="any"),
        SceneStyleRule(style="data_viz", scene_kind="data"),
        SceneStyleRule(style="retro", scene_kind="ending"),
    ]
    styles = ["neon", "glitch", "watercolor", "vector", "data_viz", "retro"]
    resolved = vector_styles.resolve_scene_styles(scenes, styles, rules)
    assert resolved == ["neon", "data_viz", "glitch", "watercolor", "retro"]


def test_resolve_styles_without_selection_uses_look_style():
    scenes = [_scene(0), _scene(1)]
    assert vector_styles.resolve_scene_styles(scenes, [], [], "documentary") == [
        "documentary",
        "documentary",
    ]
    assert vector_styles.resolve_scene_styles(scenes, ["unknown"], [], "minimal") == [
        "minimal",
        "minimal",
    ]


def test_keyword_rule_wins_when_no_kind_matches():
    scenes = [_scene(0), _scene(1, "Moonlit water"), _scene(2)]
    rules = [SceneStyleRule(style="sketch", scene_kind="any", keywords=["MOONLIT"])]
    assert vector_styles.resolve_scene_styles(scenes, ["neon", "sketch"], rules) == [
        "neon",
        "sketch",
        "neon",
    ]


def test_brief_accepts_multiple_styles_and_rules():
    brief = VectorBrief(
        idea=IDEA,
        styles=["neon", "watercolor", "neon"],
        style_rules=[
            {"style": "neon", "scene_kind": "opening"},
            {"style": "watercolor", "keywords": [" Moon ", "moon", ""]},
        ],
    )
    assert brief.styles == ["neon", "watercolor"]
    assert brief.style_rules[1].keywords == ["moon"]


@pytest.mark.parametrize(
    "payload",
    [
        {"styles": ["not-a-style"]},
        {"styles": ["neon"], "style_rules": [{"style": "retro", "scene_kind": "ending"}]},
        {"styles": [], "style_rules": [{"style": "neon", "scene_kind": "ending"}]},
        {"styles": ["neon"], "style_rules": [{"style": "neon", "scene_kind": "unknown"}]},
    ],
)
def test_invalid_style_payloads_are_rejected(payload):
    with pytest.raises(ValueError):
        VectorBrief(idea=IDEA, **payload)
    with pytest.raises(ValueError):
        ProductionRequest(idea=IDEA, **payload)


def test_rule_keywords_are_trimmed_and_deduplicated():
    rule = SceneStyleRule(style="neon", scene_kind="ending", keywords=[" Moon ", "moon", "", "sea"])
    assert rule.keywords == ["moon", "sea"]


def test_questions_list_every_vector_style_preset():
    visual = next(layer for layer in QUESTIONS if layer["id"] == "visual")
    question = next(item for item in visual["questions"] if item["key"] == "styles")
    assert question["multi"] is True
    assert question["options"] == list(vector_styles.VECTOR_STYLE_IDS)


def test_plan_finalize_assigns_styles_per_scene():
    brief = VectorBrief(
        idea=IDEA,
        duration_seconds=12,
        styles=["neon", "watercolor"],
        style_rules=[
            {"style": "neon", "scene_kind": "opening"},
            {"style": "watercolor", "scene_kind": "ending"},
        ],
    )
    ctx = StationContext(data_dir=Path("/tmp/pvse-test-data"))
    station = PlanStation()
    plan = station.fallback(brief, ctx)
    finalized = station.finalize(plan, brief, ctx)
    assert finalized.styles == ["neon", "watercolor"]
    assert finalized.scenes[0].style == "neon"
    assert finalized.scenes[-1].style == "watercolor"
    assert all(scene.style == "neon" for scene in finalized.scenes[1:-1])


def test_fallback_run_applies_finalize():
    brief = VectorBrief(idea=IDEA, duration_seconds=12, styles=["neon", "retro"])
    ctx = StationContext(data_dir=Path("/tmp/pvse-test-data"))
    result = run_single_assisted(PlanStation(), brief, ctx)
    assert [scene.style for scene in result.output.scenes] == ["neon", "retro", "neon"]


def test_design_uses_preset_palette_font_and_label(tmp_path):
    scene = _scene(0, "The opening hook")
    neon = design.design_scene_assets(scene, "16:9", "neon", 3, tmp_path / "neon", 640, 360)
    retro = design.design_scene_assets(scene, "16:9", "retro", 3, tmp_path / "retro", 640, 360)
    assert neon["style"] == "neon"
    assert neon["display_font"] == vector_styles.preset_font("neon")
    assert retro["display_font"] == vector_styles.preset_font("retro")
    neon_svg = Path(neon["layers"]["background"]["path"]).read_text(encoding="utf-8")
    assert vector_styles.VECTOR_STYLES["neon"].palette["bg_top"] in neon_svg
    assert "Neon Cyberpunk" in neon_svg
    assert neon_svg != Path(retro["layers"]["background"]["path"]).read_text(encoding="utf-8")


def test_storyboard_and_vsdl_follow_scene_styles(tmp_path):
    line = build_vector_line(fake_render)
    engine = LineEngine(tmp_path / "runs", {line.id: line})
    run = engine.create_run(
        "vector",
        {
            "idea": IDEA,
            "duration_seconds": 12,
            "styles": ["neon", "data_viz"],
            "style_rules": [
                {"style": "neon", "scene_kind": "opening"},
                {"style": "data_viz", "scene_kind": "ending"},
            ],
        },
    )
    plan = engine.get_artifact(run.id, "plan")
    assert plan["styles"] == ["neon", "data_viz"]
    assert plan["scenes"][0]["style"] == "neon"
    assert plan["scenes"][-1]["style"] == "data_viz"

    rec = run.stations[0]
    run = engine.decide(run.id, rec.id, "approve", token=rec.decision_token)
    storyboard = engine.get_artifact(run.id, "storyboard")
    first_svg = (engine.store.run_dir(run.id) / storyboard["previews"][0]).read_text(encoding="utf-8")
    assert vector_styles.VECTOR_STYLES["neon"].palette["bg_top"] in first_svg
    last_svg = (engine.store.run_dir(run.id) / storyboard["previews"][-1]).read_text(encoding="utf-8")
    assert vector_styles.VECTOR_STYLES["data_viz"].palette["bg_top"] in last_svg


def test_every_preset_has_an_effect_profile():
    for style_id in vector_styles.VECTOR_STYLE_IDS:
        effects = vector_styles.effects_for(style_id)
        assert effects["look"]
        assert effects["easing"] in {"cubic_out", "expo_out", "back_out"}
        for key in ("bloom", "light_sweep", "vignette", "grain", "halftone", "boil", "parallax", "depth_of_field", "smear"):
            assert 0.0 <= float(effects[key]) <= 1.0
    assert vector_styles.effects_for("cosmic_nebula")["look"] == "cosmic"
    assert vector_styles.effects_for("glass_morphism")["look"] == "glass"
    assert vector_styles.effects_for("liquid_gradient")["look"] == "liquid"
    assert vector_styles.effects_for("risograph")["look"] == "risograph"
    assert vector_styles.effects_for("bold_action")["look"] == "action"
    assert "Animated film grain" in vector_styles.effect_tags(vector_styles.effects_for("risograph"))
    assert "2.5D parallax depth" in vector_styles.effect_tags(vector_styles.effects_for("cosmic_nebula"))
    assert vector_styles.effect_tags(vector_styles.effects_for("vector")) == []
    assert vector_styles.effects_for("unknown-style")["look"] == "clean"


@pytest.mark.parametrize(
    ("style_id", "marker"),
    [
        ("cosmic_nebula", "cxFlare"),
        ("glass_morphism", "glPanel"),
        ("liquid_gradient", "lqHi"),
        ("risograph", "rgGrain"),
        ("bold_action", "acBrush"),
        ("isometric", "polygon"),
        ("claymation", "clClay"),
        ("watercolor", "clClay"),
        ("paper", "paGrain"),
        ("sketch", "skWobble"),
        ("neon", "neGlow"),
        ("retro", "rtScan"),
        ("glitch", "gxScan"),
        ("silhouette", 'data-look="silhouette"'),
        ("cel_shaded", 'data-look="cel"'),
    ],
)
def test_design_draws_the_look_for_each_style(tmp_path, style_id, marker):
    layout = design.design_scene_assets(_scene(0, "Test scene"), "16:9", style_id, 1, tmp_path / style_id, 960, 540)
    bg = Path(layout["layers"]["background"]["path"]).read_text(encoding="utf-8")
    assert marker in bg
    assert layout["style"] == style_id
    assert layout["effects"]["look"] == vector_styles.effects_for(style_id)["look"]
    assert layout["effects"]["accent"] == vector_styles.VECTOR_STYLES[style_id].palette["accent"]
    if vector_styles.effects_for(style_id)["parallax"] > 0:
        assert layout["layers"]["background"]["depth"] < layout["layers"]["title"]["depth"]
    else:
        assert layout["layers"]["background"]["depth"] == layout["layers"]["title"]["depth"] == 1.0


def test_title_gets_style_treatment(tmp_path):
    scene = _scene(0, "Cosmic title")
    cosmic = design.design_scene_assets(scene, "16:9", "cosmic_nebula", 1, tmp_path / "c", 960, 540)
    assert "tGlow" in Path(cosmic["layers"]["title"]["path"]).read_text(encoding="utf-8")
    riso = design.design_scene_assets(scene, "16:9", "risograph", 1, tmp_path / "r", 960, 540)
    assert 'fill-opacity="0.75"' in Path(riso["layers"]["title"]["path"]).read_text(encoding="utf-8")
    action = design.design_scene_assets(scene, "16:9", "bold_action", 1, tmp_path / "a", 960, 540)
    assert 'font-style="italic"' in Path(action["layers"]["title"]["path"]).read_text(encoding="utf-8")


def test_compiled_props_carry_effects_depth_and_easing(tmp_path):
    from pvse.production.vsdl import build_vsdl, compile_to_props

    scene = _scene(0, "Neon night").model_copy(update={"style": "cosmic_nebula"})
    script = Script(title="Neon", logline="A neon night.", scenes=[scene], total_duration=2.0)
    layout = design.design_scene_assets(scene, "16:9", "cosmic_nebula", 1, tmp_path, 960, 540)
    document, assets = build_vsdl("prod-1", script, "16:9", {0: layout})
    assert document["metadata"]["scene_styles"] == ["cosmic_nebula"]
    props = compile_to_props(document, assets)
    shot = props["shots"][0]
    assert shot["effects"]["look"] == "cosmic"
    assert shot["effects"]["parallax"] > 0
    depths = {layer["id"]: layer["depth"] for layer in shot["layers"]}
    assert depths["background"] < depths["title"]
    easings = {
        kf["easing"]
        for layer in shot["layers"]
        for anim in layer["animations"]
        for kf in anim["keyframes"]
    }
    assert "expo_out" in easings
    assert all(kf.get("easing") for kf in shot["camera"]["keyframes"])
