"""Rive renderer adapter implementation.

Rive is the vector motion graphics engine for PVSE: it outputs
vector-graphics motion (2D and 3D) suitable for presenting whole
stories. Compiles VSDL scenes to a Rive IR and executes rendering via
the `rive` CLI when available. The engine binary is not installed in
the dev environment, so render execution is reported as unavailable.
"""

import hashlib
import json
from typing import Any, Callable, Dict, List

from pvse.renderer.external_base import ExternalEngineAdapter
from pvse.renderer.interface import RenderEstimate, RenderProfile


class RiveAdapter(ExternalEngineAdapter):
    """Rive-based renderer adapter for vector motion graphics (2D and 3D)."""

    renderer_id = "rive"
    supported_profiles = ["draft", "preview", "production"]

    @property
    def capabilities(self) -> Dict[str, Any]:
        return {
            "max_resolution": {"width": 3840, "height": 2160},
            "supported_formats": ["mp4", "webm"],
            "max_layers_per_shot": 30,
            "supports_camera_movement": True,
            "supports_audio": False,
            "supports_3d": True,
            "supports_vector": True,
            "cpu_only": True,
        }

    def validate(self, scene_doc: Dict[str, Any]) -> List[str]:
        """Check for features Rive cannot support (e.g., unsupported asset formats)."""
        unsupported: List[str] = []
        for shot in scene_doc.get("shots", []):
            for layer in shot.get("layers", []):
                asset_ref = layer.get("asset_ref") or {}
                asset_format = asset_ref.get("format")
                if asset_format and asset_format not in self.capabilities["supported_formats"]:
                    unsupported.append(
                        f"Shot {shot.get('shot_id')}: asset format {asset_format} not supported by Rive"
                    )
        return unsupported

    def estimate(
        self,
        scene_doc: Dict[str, Any],
        profile: RenderProfile,
    ) -> RenderEstimate:
        """Estimate render cost for a Rive scene."""
        duration_frames = scene_doc.get("duration_frames", 0)
        # Vector animations are cheap per frame
        estimated_seconds = duration_frames * 0.2
        if profile.width >= 3840:
            estimated_seconds *= 2.0  # 4K is ~2x the pixels

        layer_count = sum(len(shot.get("layers", [])) for shot in scene_doc.get("shots", []))
        peak_memory = layer_count * 40 + 512

        return RenderEstimate(
            estimated_frames=duration_frames,
            estimated_cpu_seconds=estimated_seconds,
            peak_memory_mb=int(peak_memory),
            temp_storage_mb=duration_frames * 4,
            supported=True,
            warnings=[],
        )

    def compile(
        self,
        scene_doc: Dict[str, Any],
        asset_resolver: Callable[[str, str], str],
    ) -> Dict[str, Any]:
        """Compile VSDL to a Rive IR."""
        canonical = json.dumps(scene_doc, sort_keys=True)
        input_hash = "sha256:" + hashlib.sha256(canonical.encode()).hexdigest()
        return {
            "engine": "rive",
            "scene": scene_doc,
            "input_hash": input_hash,
            "warnings": [],
        }


__all__ = ["RiveAdapter"]
