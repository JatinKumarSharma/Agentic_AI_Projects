"""Vector animation style presets and per-scene style rules.

Every built-in preset from ``pvse.domain.animation_styles`` is listed here with a
render palette and a display font, so a brief can pick any number of styles and
say which style belongs to which kind of scene.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Sequence

from pvse.domain.animation_styles import create_builtin_presets

SERIF_FONT = "Georgia, 'Times New Roman', serif"
SANS_FONT = "'Segoe UI', 'Helvetica Neue', Arial, sans-serif"
MONO_FONT = "'Courier New', Courier, monospace"


@dataclass(frozen=True)
class VectorStylePreset:
    id: str
    label: str
    category: str
    description: str
    palette: dict[str, str]
    display_font: str
    effects: dict[str, Any]


SCENE_KINDS: tuple[dict[str, str], ...] = (
    {
        "id": "any",
        "label": "Any scene",
        "description": "Scenes not claimed by another rule.",
    },
    {
        "id": "opening",
        "label": "Opening scene",
        "description": "The first scene of the video.",
    },
    {
        "id": "data",
        "label": "Data & numbers",
        "description": "Scenes with figures, percentages or data words.",
    },
    {
        "id": "climax",
        "label": "Action & turning points",
        "description": "Scenes with conflict, danger or a sudden turn.",
    },
    {
        "id": "explainer",
        "label": "Explainer scenes",
        "description": "Other middle scenes that explain the idea.",
    },
    {
        "id": "ending",
        "label": "Ending scene",
        "description": "The last scene of the video.",
    },
)
SCENE_KIND_IDS: tuple[str, ...] = tuple(kind["id"] for kind in SCENE_KINDS)

_DATA_WORDS = re.compile(
    r"\b(percent|percentage|data|graph|chart|statistic|statistics|number|numbers|"
    r"million|billion|trillion|thousand|average|rate|growth|increase|increases|"
    r"decrease|decreases|double|doubled|halves|half|ratio|twice|one third|two thirds)\b",
    re.IGNORECASE,
)
_CLIMAX_WORDS = re.compile(
    r"\b(but|however|suddenly|problem|danger|risk|warn|warns|warning|crash|"
    r"collapse|explode|explodes|storm|flood|fight|battle|crisis|shock|surprise|"
    r"climax|worst|deadly|threat|threatens|turning point|breaks|broken)\b",
    re.IGNORECASE,
)

_SPEC: dict[str, tuple[str, str, dict[str, str], str]] = {
    "vector": (
        "Core vector",
        SANS_FONT,
        {"bg_top": "#0b1220", "bg_bottom": "#17233b", "ink": "#f4f6fb", "accent": "#3aa0ff", "muted": "#9fb3cf", "plate": "#0a101c"},
        "Clean, professional vector graphics with flat colors and smooth motion.",
    ),
    "motion_graphics": (
        "Motion",
        SANS_FONT,
        {"bg_top": "#12061f", "bg_bottom": "#2b0b46", "ink": "#fff5ff", "accent": "#ff45c8", "muted": "#c9a6de", "plate": "#100519"},
        "Dynamic motion graphics with kinetic typography and shape transitions.",
    ),
    "simple": (
        "Minimal",
        SANS_FONT,
        {"bg_top": "#f7f5f0", "bg_bottom": "#e9e5dc", "ink": "#17181c", "accent": "#e0522d", "muted": "#5f6470", "plate": "#14161c"},
        "Ultra-minimal flat design with basic shapes and movement.",
    ),
    "flat": (
        "Minimal",
        SANS_FONT,
        {"bg_top": "#eaf1f8", "bg_bottom": "#d6e2f0", "ink": "#102033", "accent": "#1f6feb", "muted": "#44566e", "plate": "#101c2c"},
        "Modern flat design with solid colors and subtle shadows.",
    ),
    "cutout": (
        "Paper & craft",
        SERIF_FONT,
        {"bg_top": "#f2e7d5", "bg_bottom": "#e4d1b4", "ink": "#2a1c12", "accent": "#c24f2a", "muted": "#6a5542", "plate": "#22160e"},
        "Paper cutout/collage style with paper textures and slight imperfections.",
    ),
    "whiteboard": (
        "Hand-drawn",
        SANS_FONT,
        {"bg_top": "#ffffff", "bg_bottom": "#f5f5f2", "ink": "#111318", "accent": "#2f6bff", "muted": "#545a66", "plate": "#14161c"},
        "Hand-drawn whiteboard style with marker lines and eraser effects.",
    ),
    "silhouette": (
        "High contrast",
        SANS_FONT,
        {"bg_top": "#0b0b0c", "bg_bottom": "#1c1c20", "ink": "#ffffff", "accent": "#ffcc33", "muted": "#b9b9c0", "plate": "#050506"},
        "Solid black/color shapes only - dramatic high-contrast storytelling.",
    ),
    "line_art": (
        "Hand-drawn",
        SERIF_FONT,
        {"bg_top": "#f8f4ea", "bg_bottom": "#ece4d4", "ink": "#1b1a17", "accent": "#8a3b1e", "muted": "#5a5142", "plate": "#17140f"},
        "Traditional ink line drawing with varying line weights.",
    ),
    "isometric": (
        "3D-like",
        SANS_FONT,
        {"bg_top": "#0f1c2b", "bg_bottom": "#1b3247", "ink": "#eef6ff", "accent": "#4fd1b5", "muted": "#9db6cc", "plate": "#0c1724"},
        "Isometric projection with 3D-like depth in 2D space.",
    ),
    "claymation": (
        "3D-like",
        SERIF_FONT,
        {"bg_top": "#f4e4d4", "bg_bottom": "#e5c9ae", "ink": "#3a1f12", "accent": "#b23a18", "muted": "#5a3c2b", "plate": "#2b180e"},
        "Stop-motion clay animation look with fingerprints and imperfections.",
    ),
    "paper": (
        "Paper & craft",
        SERIF_FONT,
        {"bg_top": "#f5eedf", "bg_bottom": "#e7dcc4", "ink": "#262019", "accent": "#a4552f", "muted": "#6b5d49", "plate": "#241d15"},
        "Paper texture with fold/crumple effects and paper shadows.",
    ),
    "pop_up": (
        "Paper & craft",
        SERIF_FONT,
        {"bg_top": "#102a43", "bg_bottom": "#1e4468", "ink": "#fff8e6", "accent": "#ffb648", "muted": "#b5c9dd", "plate": "#0b1e33"},
        "Pop-up book style with 3D paper elements that fold/unfold.",
    ),
    "cel_shaded": (
        "Anime",
        SANS_FONT,
        {"bg_top": "#14162e", "bg_bottom": "#2a2b57", "ink": "#fff6e8", "accent": "#ff7a45", "muted": "#b7b9e0", "plate": "#0f1124"},
        "Anime-style cel shading with hard shadows and highlights.",
    ),
    "watercolor": (
        "Hand-drawn",
        SERIF_FONT,
        {"bg_top": "#f3f6f4", "bg_bottom": "#dcebe4", "ink": "#17302a", "accent": "#3f8f7a", "muted": "#48605a", "plate": "#122420"},
        "Soft watercolor painting with bleeding edges and paper texture.",
    ),
    "sketch": (
        "Hand-drawn",
        SERIF_FONT,
        {"bg_top": "#f7f5f0", "bg_bottom": "#e6e2d8", "ink": "#1a1a1a", "accent": "#4a4a4a", "muted": "#5c5c5c", "plate": "#141414"},
        "Rough pencil/charcoal sketch with visible strokes.",
    ),
    "retro": (
        "Retro & digital",
        MONO_FONT,
        {"bg_top": "#1a0b2e", "bg_bottom": "#32124f", "ink": "#fdf2ff", "accent": "#29e0c8", "muted": "#c2a7e0", "plate": "#120721"},
        "8-bit/16-bit retro game aesthetic with pixel art.",
    ),
    "glitch": (
        "Retro & digital",
        MONO_FONT,
        {"bg_top": "#05070a", "bg_bottom": "#0f1c22", "ink": "#eafffa", "accent": "#ff2e6d", "muted": "#8fb7b0", "plate": "#040609"},
        "Digital glitch effects with RGB shift and scanlines.",
    ),
    "neon": (
        "Retro & digital",
        SANS_FONT,
        {"bg_top": "#06030f", "bg_bottom": "#160a2e", "ink": "#f7f3ff", "accent": "#ff2bd6", "muted": "#b9a3e6", "plate": "#050310"},
        "Neon glow effects with dark backgrounds and glow blooms.",
    ),
    "abstract": (
        "Abstract",
        SANS_FONT,
        {"bg_top": "#101010", "bg_bottom": "#232323", "ink": "#fafafa", "accent": "#f5c542", "muted": "#b3b3b3", "plate": "#0b0b0b"},
        "Pure geometric abstraction with shape morphing.",
    ),
    "particle": (
        "Abstract",
        SANS_FONT,
        {"bg_top": "#04121c", "bg_bottom": "#0c2a3a", "ink": "#effaff", "accent": "#5ce1e6", "muted": "#93b9c7", "plate": "#03101a"},
        "Particle-based animation for organic effects.",
    ),
    "data_viz": (
        "Data",
        SANS_FONT,
        {"bg_top": "#0b1320", "bg_bottom": "#142238", "ink": "#f1f6ff", "accent": "#3ddc97", "muted": "#9bb1cc", "plate": "#08101a"},
        "Clean data viz with animated charts and graphs.",
    ),
    "cosmic_nebula": (
        "Cinematic FX",
        SANS_FONT,
        {"bg_top": "#05040f", "bg_bottom": "#1a0b3a", "ink": "#fff7f2", "accent": "#ff9a3d", "muted": "#b9a8e8", "plate": "#08051a",
         "accent2": "#ff4fd8", "accent3": "#4f8cff", "accent4": "#39e6c8"},
        "Deep-space gradients, nebula clouds, glow beam, starfield and lens flare.",
    ),
    "glass_morphism": (
        "Cinematic FX",
        SANS_FONT,
        {"bg_top": "#12071f", "bg_bottom": "#2a0f3d", "ink": "#fbf6ff", "accent": "#ff5fd2", "muted": "#c7b3dd", "plate": "#150a22",
         "accent2": "#4de1ff", "accent3": "#ff9a3d"},
        "Frosted glass panels over chromatic light streaks, sparkles and soft glow.",
    ),
    "liquid_gradient": (
        "Cinematic FX",
        SANS_FONT,
        {"bg_top": "#1a0a4a", "bg_bottom": "#3a0f6b", "ink": "#fff5fb", "accent": "#ff4fa3", "muted": "#d3bdf5", "plate": "#1a0a3d",
         "accent2": "#4b6bff", "accent3": "#ff9ad2"},
        "Glossy magenta-to-blue gradient blobs with rim light and soft depth.",
    ),
    "risograph": (
        "Paper & craft",
        SANS_FONT,
        {"bg_top": "#f6efe6", "bg_bottom": "#efe3d3", "ink": "#2a2233", "accent": "#c8457a", "muted": "#5d5068", "plate": "#221a2c",
         "accent2": "#3f9bb8", "accent3": "#e0a92e", "accent4": "#e8795a"},
        "Textured flat shapes with stippled grain, soft pastel inks and print feel.",
    ),
    "bold_action": (
        "Hand-drawn",
        SANS_FONT,
        {"bg_top": "#8a2a12", "bg_bottom": "#5e170b", "ink": "#fff6e6", "accent": "#f4c95d", "muted": "#ffd9b8", "plate": "#1e0d08",
         "accent2": "#f2c66b", "accent3": "#2a1109"},
        "Flat bold shapes on a painterly brush-textured ground with dramatic composition.",
    ),
}


def _fx(look: str, **values: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "look": look,
        "bloom": 0.0,
        "light_sweep": 0.0,
        "vignette": 0.0,
        "grain": 0.0,
        "halftone": 0.0,
        "boil": 0.0,
        "parallax": 0.0,
        "depth_of_field": 0.0,
        "smear": 0.0,
        "easing": "cubic_out",
    }
    base.update(values)
    return base


_EFFECTS: dict[str, dict[str, Any]] = {
    "vector": _fx("clean"),
    "motion_graphics": _fx("clean", bloom=0.25, light_sweep=0.3, smear=0.7, easing="expo_out"),
    "simple": _fx("clean"),
    "flat": _fx("clean"),
    "cutout": _fx("paper", grain=0.35, parallax=0.5, depth_of_field=0.2, easing="back_out"),
    "whiteboard": _fx("sketch", grain=0.15, boil=0.9),
    "silhouette": _fx("silhouette", bloom=0.2, light_sweep=0.4, vignette=0.5, easing="expo_out"),
    "line_art": _fx("sketch", grain=0.25, boil=0.7),
    "isometric": _fx("isometric", bloom=0.2, light_sweep=0.45, vignette=0.35, grain=0.1, parallax=0.8, depth_of_field=0.45, easing="expo_out"),
    "claymation": _fx("clay", grain=0.3, boil=0.25, vignette=0.3, parallax=0.4, depth_of_field=0.2, easing="back_out"),
    "paper": _fx("paper", grain=0.45, parallax=0.45, depth_of_field=0.2, easing="back_out"),
    "pop_up": _fx("paper", bloom=0.25, grain=0.2, parallax=0.85, depth_of_field=0.4, easing="back_out"),
    "cel_shaded": _fx("cel", bloom=0.2, light_sweep=0.35, grain=0.12, parallax=0.5, depth_of_field=0.3, easing="expo_out"),
    "watercolor": _fx("watercolor", grain=0.4, parallax=0.35, depth_of_field=0.15),
    "sketch": _fx("sketch", grain=0.45, boil=0.85),
    "retro": _fx("retro", bloom=0.2, halftone=0.35, grain=0.2),
    "glitch": _fx("glitch", bloom=0.35, light_sweep=0.25, grain=0.35, halftone=0.2, smear=0.6, easing="expo_out"),
    "neon": _fx("neon", bloom=0.85, light_sweep=0.35, vignette=0.45, grain=0.15, parallax=0.5, depth_of_field=0.35, smear=0.4, easing="expo_out"),
    "abstract": _fx("clean", light_sweep=0.3, smear=0.5, easing="expo_out"),
    "particle": _fx("clean", bloom=0.45, light_sweep=0.3, grain=0.15, parallax=0.7, depth_of_field=0.4, easing="expo_out"),
    "data_viz": _fx("clean", bloom=0.15),
    "cosmic_nebula": _fx("cosmic", bloom=0.75, light_sweep=0.55, vignette=0.55, grain=0.3, parallax=0.95, depth_of_field=0.55, smear=0.3, easing="expo_out"),
    "glass_morphism": _fx("glass", bloom=0.7, light_sweep=0.6, vignette=0.4, grain=0.18, parallax=0.7, depth_of_field=0.4, smear=0.35, easing="expo_out"),
    "liquid_gradient": _fx("liquid", bloom=0.45, light_sweep=0.5, vignette=0.4, grain=0.2, parallax=0.85, depth_of_field=0.45, smear=0.55, easing="expo_out"),
    "risograph": _fx("risograph", grain=0.65, halftone=0.35, boil=0.3, parallax=0.4, depth_of_field=0.2, easing="back_out"),
    "bold_action": _fx("action", bloom=0.25, light_sweep=0.35, vignette=0.5, grain=0.35, parallax=0.8, depth_of_field=0.35, smear=0.9, easing="expo_out"),
}

_EFFECT_LABELS: tuple[tuple[str, str], ...] = (
    ("bloom", "Glow / bloom"),
    ("light_sweep", "Directional light sweep"),
    ("vignette", "Vignette"),
    ("grain", "Animated film grain"),
    ("halftone", "Halftone texture"),
    ("boil", "Line boil (12 fps)"),
    ("parallax", "2.5D parallax depth"),
    ("depth_of_field", "Depth of field"),
    ("smear", "Smear frames on fast moves"),
)


def effect_tags(effects: dict[str, Any]) -> list[str]:
    """Human-readable names of the active visual effects in a profile."""
    return [label for key, label in _EFFECT_LABELS if float(effects.get(key, 0) or 0) > 0]


def effects_for(style_id: str) -> dict[str, Any]:
    """Copy of the visual-effect profile for a style (neutral if unknown)."""
    profile = _EFFECTS.get(style_id)
    return dict(profile) if profile else _fx("clean")


def _builtin_meta() -> dict[str, tuple[str, str]]:
    meta: dict[str, tuple[str, str]] = {}
    for preset in create_builtin_presets():
        style_type = getattr(preset.style_type, "value", str(preset.style_type))
        meta[style_type] = (preset.name, preset.description)
    return meta


def _build_styles() -> dict[str, VectorStylePreset]:
    meta = _builtin_meta()
    styles: dict[str, VectorStylePreset] = {}
    for style_id, (category, font, palette, fallback_description) in _SPEC.items():
        label, description = meta.get(style_id, (style_id.replace("_", " ").title(), fallback_description))
        styles[style_id] = VectorStylePreset(
            id=style_id,
            label=label,
            category=category,
            description=description,
            palette=dict(palette),
            display_font=font,
            effects=effects_for(style_id),
        )
    return styles


VECTOR_STYLES: dict[str, VectorStylePreset] = _build_styles()
VECTOR_STYLE_IDS: tuple[str, ...] = tuple(VECTOR_STYLES)


def is_vector_style(style_id: str) -> bool:
    return style_id in VECTOR_STYLES


def preset_palette(style_id: str) -> dict[str, str] | None:
    preset = VECTOR_STYLES.get(style_id)
    return dict(preset.palette) if preset else None


def preset_font(style_id: str) -> str | None:
    preset = VECTOR_STYLES.get(style_id)
    return preset.display_font if preset else None


def style_label(style_id: str) -> str:
    preset = VECTOR_STYLES.get(style_id)
    return preset.label if preset else style_id.upper()


def presets_payload() -> dict[str, Any]:
    return {
        "styles": [
            {
                "id": preset.id,
                "label": preset.label,
                "category": preset.category,
                "description": preset.description,
                "palette": {
                    "bg_top": preset.palette["bg_top"],
                    "bg_bottom": preset.palette["bg_bottom"],
                    "accent": preset.palette["accent"],
                    "ink": preset.palette["ink"],
                },
                "effects": dict(preset.effects),
                "effect_tags": effect_tags(preset.effects),
            }
            for preset in VECTOR_STYLES.values()
        ],
        "scene_kinds": [dict(kind) for kind in SCENE_KINDS],
    }


def _scene_text(scene: Any) -> str:
    if isinstance(scene, dict):
        parts = [scene.get("title", ""), scene.get("on_screen_text", ""), scene.get("narration", "")]
    else:
        parts = [
            getattr(scene, "title", ""),
            getattr(scene, "on_screen_text", ""),
            getattr(scene, "narration", ""),
        ]
    return " ".join(str(part) for part in parts if part)


def scene_kind_for(scene: Any, index: int, total: int) -> str:
    """Classify a scene as opening, ending, data, climax or explainer."""
    if index <= 0:
        return "opening"
    if index >= total - 1:
        return "ending"
    text = _scene_text(scene)
    if re.search(r"\d", text) or _DATA_WORDS.search(text):
        return "data"
    if _CLIMAX_WORDS.search(text):
        return "climax"
    return "explainer"


def _rule_parts(rule: Any) -> tuple[str, str, list[str]]:
    if isinstance(rule, dict):
        style = str(rule.get("style", ""))
        kind = str(rule.get("scene_kind", "any") or "any")
        raw_keywords = rule.get("keywords") or []
    else:
        style = str(getattr(rule, "style", ""))
        kind = str(getattr(rule, "scene_kind", "any") or "any")
        raw_keywords = getattr(rule, "keywords", None) or []
    keywords = [str(word).strip().lower() for word in raw_keywords if str(word).strip()]
    return style, kind, keywords


def _keywords_match(text: str, keywords: Sequence[str]) -> bool:
    lowered = text.lower()
    return any(word in lowered for word in keywords)


def resolve_scene_styles(
    scenes: Sequence[Any],
    styles: Sequence[str],
    rules: Sequence[Any],
    fallback_style: str = "cinematic",
) -> list[str]:
    """Pick one style per scene from the selected presets and scene rules.

    With no rules, selected styles cycle scene by scene in the order chosen.
    With rules, exact scene-kind rules win, then keyword mentions, then
    "any scene" rules, and the remaining scenes use the first selected style.
    """
    preferred = [style for style in styles if style in VECTOR_STYLES]
    if not preferred:
        return [fallback_style for _ in scenes]
    targeted: list[tuple[str, str, list[str]]] = []
    catch_all: str | None = None
    for rule in rules:
        style, kind, keywords = _rule_parts(rule)
        if style not in preferred:
            continue
        if kind == "any" and not keywords:
            if catch_all is None:
                catch_all = style
            continue
        targeted.append((style, kind, keywords))
    total = len(scenes)
    resolved: list[str] = []
    for index, scene in enumerate(scenes):
        if not targeted:
            resolved.append(preferred[index % len(preferred)])
            continue
        kind = scene_kind_for(scene, index, total)
        text = _scene_text(scene)
        chosen: str | None = None
        for style, rule_kind, _ in targeted:
            if rule_kind == kind and rule_kind != "any":
                chosen = style
                break
        if chosen is None:
            for style, _, keywords in targeted:
                if keywords and _keywords_match(text, keywords):
                    chosen = style
                    break
        if chosen is None:
            chosen = catch_all or preferred[0]
        resolved.append(chosen)
    return resolved
