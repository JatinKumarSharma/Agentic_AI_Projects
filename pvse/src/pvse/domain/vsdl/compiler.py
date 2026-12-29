"""VSDL compiler - converts validated VSDL to renderer intermediate representation.

Phase 0: Compiles VSDL to Remotion composition props (TypeScript).
Future phases: Support Blender, Manim, and custom renderers.
"""

import hashlib
import json
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from pvse.domain.registry.asset_registry import AssetRegistry


class CompileResult:
    """Result of VSDL compilation."""

    def __init__(
        self,
        remotion_props: Dict[str, Any],
        input_hash: str,
        render_manifest: Dict[str, Any],
        warnings: List[str],
    ):
        self.remotion_props = remotion_props
        self.input_hash = input_hash
        self.render_manifest = render_manifest
        self.warnings = warnings

    def to_dict(self) -> Dict[str, Any]:
        return {
            "remotion_props": self.remotion_props,
            "input_hash": self.input_hash,
            "render_manifest": self.render_manifest,
            "warnings": self.warnings,
        }


class VsdlCompiler:
    """Compiles validated VSDL documents into renderer-specific IR."""

    def __init__(self, asset_registry: AssetRegistry, renderer_version: str = "1.0.0"):
        self._registry = asset_registry
        self._renderer_version = renderer_version

    def compile(
        self,
        vsdl_document: Dict[str, Any],
        asset_resolver: Callable[[str, str], str],
    ) -> CompileResult:
        """Compile a VSDL document to Remotion intermediate representation.

        Args:
            vsdl_document: Validated VSDL scene document.
            asset_resolver: Callable that resolves (asset_id, version) -> file path.

        Returns:
            CompileResult with Remotion props, input hash, and manifest.
        """
        warnings: List[str] = []

        # 1. Resolve all asset references to file paths
        asset_map: Dict[str, str] = {}
        for shot in vsdl_document.get("shots", []):
            for layer in shot.get("layers", []):
                asset_ref = layer.get("asset_ref", {})
                asset_id = str(asset_ref.get("asset_id", ""))
                version = asset_ref.get("version", "")
                key = f"{asset_id}:{version}"

                if key not in asset_map:
                    try:
                        file_path = asset_resolver(asset_id, version)
                        asset_map[key] = file_path
                    except KeyError:
                        warnings.append(f"Asset {key} not found in registry")

        # 2. Build shot timeline
        shots = vsdl_document.get("shots", [])
        duration_frames = vsdl_document.get("duration_frames", 0)
        frame_rate = vsdl_document.get("canvas", {}).get("frame_rate", 30)

        # 3. Compute input hash for cache lookup
        canonical = json.dumps(vsdl_document, sort_keys=True)
        asset_checksums = ":".join(sorted(asset_map.values()))
        hash_input = f"{canonical}:{asset_checksums}:remotion:{self._renderer_version}"
        input_hash = "sha256:" + hashlib.sha256(hash_input.encode()).hexdigest()

        # 4. Generate Remotion composition props
        remotion_props = self._build_remotion_props(
            vsdl_document, asset_map, frame_rate
        )

        # 5. Build render manifest
        render_manifest = {
            "scene_id": vsdl_document.get("scene_id"),
            "duration_frames": duration_frames,
            "frame_rate": frame_rate,
            "canvas": vsdl_document.get("canvas"),
            "asset_count": len(asset_map),
            "shot_count": len(shots),
            "renderer": "remotion",
            "renderer_version": self._renderer_version,
        }

        return CompileResult(
            remotion_props=remotion_props,
            input_hash=input_hash,
            render_manifest=render_manifest,
            warnings=warnings,
        )

    def _build_remotion_props(
        self,
        vsdl_document: Dict[str, Any],
        asset_map: Dict[str, str],
        frame_rate: int,
    ) -> Dict[str, Any]:
        """Build Remotion composition props from VSDL document."""

        canvas = vsdl_document.get("canvas", {})
        shots = vsdl_document.get("shots", [])
        duration_frames = vsdl_document.get("duration_frames", 0)

        remotion_shots = []
        for shot in shots:
            remotion_layers = []
            for layer in shot.get("layers", []):
                asset_ref = layer.get("asset_ref", {})
                key = f"{asset_ref.get('asset_id', '')}:{asset_ref.get('version', '')}"

                remotion_layers.append(
                    {
                        "layer_id": layer.get("layer_id"),
                        "asset_path": asset_map.get(key, ""),
                        "z_index": layer.get("z_index", 0),
                        "opacity": layer.get("opacity", 1.0),
                        "blend_mode": layer.get("blend_mode", "normal"),
                        "transform": layer.get("asset_ref", {}).get("transform"),
                        "animations": layer.get("animations", []),
                        "visible": layer.get("visible", True),
                        "clipping": layer.get("clipping", False),
                    }
                )

            camera = shot.get("camera", {})
            remotion_shots.append(
                {
                    "shot_id": shot.get("shot_id"),
                    "start_frame": shot.get("start_frame", 0),
                    "end_frame": shot.get("end_frame", 0),
                    "camera": {
                        "type": camera.get("type", "orthographic"),
                        "transform": camera.get("transform"),
                        "movement": camera.get("movement"),
                        "field_of_view": camera.get("field_of_view", 60),
                    },
                    "layers": remotion_layers,
                }
            )

        return {
            "scene_id": vsdl_document.get("scene_id"),
            "duration_frames": duration_frames,
            "frame_rate": frame_rate,
            "canvas": {
                "width": canvas.get("width", 1920),
                "height": canvas.get("height", 1080),
                "background_color": canvas.get("background_color", "#000000"),
            },
            "shots": remotion_shots,
            "audio_cues": vsdl_document.get("audio_cues", []),
            "constraints": vsdl_document.get("constraints", []),
        }


__all__ = ["VsdlCompiler", "CompileResult"]