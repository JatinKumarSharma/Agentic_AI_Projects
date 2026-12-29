"""Builds a VSDL scene document from a script and compiles it to Remotion props."""

from __future__ import annotations

import base64
import uuid
from pathlib import Path
from typing import Any

from pvse.domain.vsdl.rules import ValidationRules
from pvse.domain.vsdl.validator import VsdlValidator
from pvse.production.design import ASPECTS, PALETTES
from pvse.production.models import Script

FPS = 30
_NS = uuid.UUID("2f0e6a3c-9b1d-4f4a-8c2e-7d5b1a6c9e30")
SCHEMA_PATH = Path(__file__).resolve().parents[3] / "schemas" / "vsdl" / "scene-1.0.0.json"

_PROPERTY_MAP = {
    "opacity": "opacity",
    "transform.position.x": "position_x",
    "transform.position.y": "position_y",
    "transform.scale.x": "scale",
    "transform.scale.y": "scale",
    "transform.rotation": "rotation",
}

_EASING_ALIASES: dict[str, dict[str, str]] = {
    "expo_out": {"ease_out": "expo_out", "ease_in_out": "expo_in_out"},
    "back_out": {"ease_out": "back_out"},
}


def _uid(*parts: str) -> str:
    return str(uuid.uuid5(_NS, "/".join(parts)))


def _transform(position: tuple[float, float], scale: float = 1.0, rotation: float = 0.0) -> dict[str, Any]:
    return {
        "position": {"x": position[0], "y": position[1]},
        "rotation": rotation,
        "scale": {"x": scale, "y": scale},
        "anchor": {"x": 0.5, "y": 0.5},
    }


def _opacity_track(points: list[tuple[int, float, str]]) -> dict[str, Any]:
    return {
        "property": "opacity",
        "keyframes": [{"frame": frame, "value": value, "easing": easing} for frame, value, easing in points],
    }


def _layer(
    layer_id: str,
    asset_id: str,
    position: tuple[float, float],
    z_index: int,
    animations: list[dict[str, Any]],
) -> dict[str, Any]:
    return {
        "layer_id": layer_id,
        "asset_ref": {
            "asset_id": asset_id,
            "version": "v1.0.0",
            "transform": _transform(position),
            "z_index": z_index,
            "opacity": 1.0,
            "blend_mode": "normal",
        },
        "animations": animations,
        "opacity": 1.0,
        "visible": True,
    }


def build_vsdl(
    production_id: str,
    script: Script,
    aspect: str,
    layouts: dict[int, dict[str, Any]],
    width: int | None = None,
    height: int | None = None,
) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    """Assemble and validate a VSDL document. Returns (document, assets_by_id)."""
    if width and height:
        canvas_width, canvas_height = int(width), int(height)
    else:
        canvas_width, canvas_height = ASPECTS.get(aspect, ASPECTS["16:9"])
    background_color = PALETTES["cinematic"]["bg_top"]
    shots: list[dict[str, Any]] = []
    assets: dict[str, dict[str, Any]] = {}
    scene_effects: list[dict[str, Any]] = []
    scene_styles: list[str] = []
    cursor = 0

    for scene in script.scenes:
        layout = layouts[scene.index]
        scene_effects.append(dict(layout.get("effects") or {}))
        scene_styles.append(str(layout.get("style", "")))
        frames = max(24, round(scene.duration_seconds * FPS))
        start, end = cursor, cursor + frames
        cursor = end

        fade_in_end = start + min(14, max(4, frames // 4))
        fade_out_start = end - min(10, max(3, frames // 5))
        rise_end = start + min(18, max(6, frames // 3))
        sub_in_start = start + min(16, max(4, frames // 5))
        sub_in_end = min(fade_out_start - 2, start + min(28, max(8, frames // 3)))

        asset_ids = {
            name: _uid(production_id, "asset", f"scene{scene.index}", name)
            for name in ("background", "title", "subtitle")
        }
        for name, asset_id in asset_ids.items():
            spec = layout["layers"][name]
            assets[asset_id] = {
                "path": spec["path"],
                "width": spec["width"],
                "height": spec["height"],
                "depth": float(spec.get("depth", 1.0)),
            }

        background = _layer(
            "background",
            asset_ids["background"],
            layout["layers"]["background"]["position"],
            0,
            [],
        )
        title = _layer(
            "title",
            asset_ids["title"],
            layout["layers"]["title"]["position"],
            1,
            [
                _opacity_track([(start, 0.0, "linear"), (fade_in_end, 1.0, "linear"), (fade_out_start, 1.0, "linear"), (end, 0.0, "linear")]),
                {
                    "property": "transform.position.y",
                    "keyframes": [
                        {"frame": start, "value": 0.515, "easing": "ease_out"},
                        {"frame": rise_end, "value": 0.5, "easing": "linear"},
                        {"frame": end, "value": 0.5, "easing": "linear"},
                    ],
                },
            ],
        )
        subtitle_position = layout["layers"]["subtitle"]["position"]
        subtitle = _layer(
            "subtitle",
            asset_ids["subtitle"],
            subtitle_position,
            2,
            [
                _opacity_track(
                    [
                        (start, 0.0, "linear"),
                        (sub_in_start, 0.0, "ease_out"),
                        (sub_in_end, 1.0, "linear"),
                        (fade_out_start, 1.0, "linear"),
                        (end, 0.0, "linear"),
                    ]
                ),
            ],
        )

        direction = 1 if scene.index % 2 == 0 else -1
        camera = {
            "type": "orthographic",
            "movement": {
                "type": "push_in",
                "keyframes": [
                    {"frame": start, "transform": _transform((0.5, 0.5), 1.0), "easing": "ease_in_out"},
                    {
                        "frame": end,
                        "transform": _transform((0.5 + 0.008 * direction, 0.5 + 0.004 * direction), 1.05),
                        "easing": "ease_in_out",
                    },
                ],
            },
        }

        shots.append(
            {
                "shot_id": _uid(production_id, "shot", str(scene.index)),
                "start_frame": start,
                "end_frame": end,
                "camera": camera,
                "layers": [background, title, subtitle],
            }
        )

    document = {
        "schema_version": "1.0.0",
        "project_id": _uid(production_id, "project"),
        "scene_id": _uid(production_id, "scene"),
        "canvas": {
            "width": canvas_width,
            "height": canvas_height,
            "frame_rate": FPS,
            "background_color": background_color,
        },
        "duration_frames": cursor,
        "shots": shots,
        "audio_cues": [],
        "metadata": {
            "title": script.title,
            "description": script.logline,
            "created_by": "pvse-production",
            "scene_effects": scene_effects,
            "scene_styles": scene_styles,
        },
    }
    validate_vsdl(document)
    return document, assets


def validate_vsdl(document: dict[str, Any]) -> None:
    validator = VsdlValidator(schema_path=SCHEMA_PATH)
    errors = validator.validate_structure(document)
    rules = ValidationRules(None).validate(document)
    errors.extend(f"{e.code} {e.path}: {e.message}" for e in rules.errors)
    if errors:
        raise ValueError("VSDL validation failed: " + "; ".join(errors[:5]))


def compile_to_props(
    document: dict[str, Any],
    assets: dict[str, dict[str, Any]],
    background_color: str | None = None,
) -> dict[str, Any]:
    """Compile a VSDL document into the props consumed by renderer/src/SceneComposition.tsx."""
    canvas = document["canvas"]
    background = background_color or canvas.get("background_color") or "#0b0d12"
    shots_out: list[dict[str, Any]] = []
    metadata = document.get("metadata") or {}
    scene_effects = metadata.get("scene_effects") or []

    for shot_index, shot in enumerate(document["shots"]):
        effects = dict(scene_effects[shot_index]) if shot_index < len(scene_effects) else {}
        easing_alias = _EASING_ALIASES.get(str(effects.get("easing", "")), {})
        movement = shot.get("camera", {}).get("movement") or {}
        camera_keyframes = []
        for kf in movement.get("keyframes", []):
            transform = kf.get("transform", {})
            position = transform.get("position", {"x": 0.5, "y": 0.5})
            scale = transform.get("scale", {"x": 1.0, "y": 1.0})
            camera_easing = kf.get("easing", "ease_in_out")
            if isinstance(camera_easing, str):
                camera_easing = easing_alias.get(camera_easing, camera_easing)
            camera_keyframes.append(
                {
                    "frame": kf["frame"],
                    "x": position["x"],
                    "y": position["y"],
                    "scale": scale.get("x", 1.0),
                    "rotation": transform.get("rotation", 0.0),
                    "easing": camera_easing if isinstance(camera_easing, str) else "ease_in_out",
                }
            )

        layers_out: list[dict[str, Any]] = []
        for layer in shot["layers"]:
            ref = layer["asset_ref"]
            asset = assets[ref["asset_id"]]
            svg_bytes = Path(asset["path"]).read_bytes()
            data_uri = "data:image/svg+xml;base64," + base64.b64encode(svg_bytes).decode("ascii")
            transform = ref.get("transform", {})
            position = transform.get("position", {"x": 0.5, "y": 0.5})
            anchor = transform.get("anchor", {"x": 0.5, "y": 0.5})
            scale = transform.get("scale", {"x": 1.0, "y": 1.0})

            animations = []
            for animation in layer.get("animations", []):
                prop = _PROPERTY_MAP.get(animation["property"])
                if prop is None:
                    continue
                keyframes = []
                for kf in animation["keyframes"]:
                    easing = kf.get("easing", "linear")
                    if isinstance(easing, str):
                        easing = easing_alias.get(easing, easing)
                    keyframes.append(
                        {
                            "frame": kf["frame"],
                            "value": float(kf["value"]),
                            "easing": easing if isinstance(easing, str) else "ease_in_out",
                        }
                    )
                animations.append({"property": prop, "keyframes": keyframes})

            layers_out.append(
                {
                    "id": layer["layer_id"],
                    "zIndex": ref.get("z_index", 0),
                    "svg": data_uri,
                    "width": asset["width"],
                    "height": asset["height"],
                    "position": {"x": position["x"], "y": position["y"]},
                    "anchor": {"x": anchor["x"], "y": anchor["y"]},
                    "scale": scale.get("x", 1.0),
                    "rotation": transform.get("rotation", 0.0),
                    "depth": float(asset.get("depth", 1.0)),
                    "opacity": layer.get("opacity", ref.get("opacity", 1.0)),
                    "animations": animations,
                }
            )
        layers_out.sort(key=lambda item: item["zIndex"])
        shots_out.append(
            {
                "id": shot["shot_id"],
                "startFrame": shot["start_frame"],
                "endFrame": shot["end_frame"],
                "background": background,
                "effects": effects,
                "camera": {"movement": movement.get("type", "static"), "keyframes": camera_keyframes},
                "layers": layers_out,
            }
        )

    return {
        "fps": canvas["frame_rate"],
        "width": canvas["width"],
        "height": canvas["height"],
        "durationInFrames": document.get("duration_frames") or (shots_out[-1]["endFrame"] if shots_out else 1),
        "backgroundColor": background,
        "shots": shots_out,
    }
