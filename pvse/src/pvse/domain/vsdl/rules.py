"""Semantic validation rules SV-001 through SV-015.

These rules validate VSDL documents beyond structural JSON Schema validation,
checking business logic constraints like asset existence, frame ranges, and
dependency cycles.
"""

import asyncio
import inspect
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any, List, Optional

from pvse.domain.registry.asset_registry import AssetRegistry


@dataclass(frozen=True)
class ValidationError:
    """A single semantic validation error."""

    code: str
    path: str
    message: str
    asset_id: Optional[str] = None
    version: Optional[str] = None


@dataclass(frozen=True)
class ValidationResult:
    """Result of semantic validation."""

    valid: bool
    errors: List[ValidationError]

    def __bool__(self) -> bool:
        return self.valid


class ValidationRules:
    """Semantic validation rules for VSDL documents."""

    def __init__(self, asset_registry: Optional[AssetRegistry] = None):
        self._registry = asset_registry

    def validate(self, vsdl: dict[str, Any]) -> ValidationResult:
        """Run all semantic validation rules on a VSDL document."""
        errors: List[ValidationError] = []

        shots = vsdl.get("shots", [])
        scene_duration = vsdl.get("duration_frames")

        # Track used layer IDs per shot for z_index conflict detection
        for shot in shots:
            shot_id = shot.get("shot_id", "unknown")
            start_frame = shot.get("start_frame", 0)
            end_frame = shot.get("end_frame", 0)

            # SV-003: FRAME_RANGE_INVALID
            if start_frame >= end_frame:
                errors.append(
                    ValidationError(
                        code="SV-003",
                        path=f"shots[{shots.index(shot)}].start_frame",
                        message=f"Shot {shot_id}: start_frame ({start_frame}) must be < end_frame ({end_frame})",
                    )
                )

            # SV-004: FRAME_OUT_OF_SCENE_BOUNDS
            if scene_duration and end_frame > scene_duration:
                errors.append(
                    ValidationError(
                        code="SV-004",
                        path=f"shots[{shots.index(shot)}].end_frame",
                        message=f"Shot {shot_id}: end_frame ({end_frame}) exceeds scene duration ({scene_duration})",
                    )
                )

            # SV-005: LAYER_Z_CONFLICT
            layers = shot.get("layers", [])
            z_indices: dict[Any, Any] = {}
            for layer in layers:
                asset_ref = layer.get("asset_ref", {})
                z = asset_ref.get("z_index", 0)
                lid = layer.get("layer_id", "unknown")
                if z in z_indices:
                    errors.append(
                        ValidationError(
                            code="SV-005",
                            path=f"shots[{shots.index(shot)}].layers",
                            message=f"Shot {shot_id}: layers {lid} and {z_indices[z]} share z_index {z}",
                        )
                    )
                z_indices[z] = lid

            # Validate asset refs in layers
            for layer in layers:
                asset_ref = layer.get("asset_ref", {})
                self._validate_asset_ref(
                    errors,
                    f"shots[{shots.index(shot)}].layers[{layers.index(layer)}].asset_ref",
                    asset_ref,
                )

                # SV-006: KEYFRAME_OUT_OF_BOUNDS
                animations = layer.get("animations", [])
                for anim in animations:
                    for kf in anim.get("keyframes", []):
                        kf_frame = kf.get("frame", 0)
                        if kf_frame < start_frame or kf_frame > end_frame:
                            errors.append(
                                ValidationError(
                                    code="SV-006",
                                    path=f"shots[{shots.index(shot)}].layers[{layers.index(layer)}].animations",
                                    message=f"Animation keyframe at frame {kf_frame} outside shot range [{start_frame}, {end_frame}]",
                                )
                            )

            # Validate camera
            camera = shot.get("camera", {})
            movement = camera.get("movement", {})
            movement_type = movement.get("type", "static")

            # SV-009: CAMERA_TARGET_MISSING
            if movement_type in ("track", "orbit", "follow", "lead"):
                if not movement.get("target_layer_id"):
                    errors.append(
                        ValidationError(
                            code="SV-009",
                            path=f"shots[{shots.index(shot)}].camera.movement",
                            message=f"Camera movement {movement_type} requires valid target_layer_id",
                        )
                    )

            # Validate constraints
            for constraint in vsdl.get("constraints", []):
                self._validate_constraint(
                    errors,
                    constraint,
                    [l.get("layer_id") for l in layers],
                )

        # Validate audio cues
        for cue in vsdl.get("audio_cues", []):
            self._validate_audio_cue(
                errors,
                cue,
                vsdl.get("duration_frames", 0),
            )

        # SV-014: CIRCULAR_DEPENDENCY (checked via asset registry)
        # This is done at the registry level, not per-scene

        return ValidationResult(valid=len(errors) == 0, errors=errors)

    def _validate_asset_ref(
        self,
        errors: List[ValidationError],
        path: str,
        asset_ref: dict[str, Any],
    ) -> None:
        """Validate an asset reference exists and is approved."""
        asset_id = asset_ref.get("asset_id")
        version = asset_ref.get("version")

        if not asset_id or not version:
            return  # Missing fields are caught by JSON Schema

        if self._registry is None:
            # No registry available - skip asset existence checks
            # These will be validated when a registry is provided
            return

        try:
            asset: Any = self._registry.get_asset_version(asset_id, version)
            if inspect.isawaitable(asset):
                async def _await_asset() -> Any:
                    return await asset

                try:
                    asyncio.get_running_loop()
                except RuntimeError:
                    asset = asyncio.run(_await_asset())
                else:
                    with ThreadPoolExecutor(max_workers=1) as pool:
                        asset = pool.submit(asyncio.run, _await_asset()).result()
        except KeyError:
            errors.append(
                ValidationError(
                    code="SV-001",
                    path=path,
                    message=f"Asset {asset_id} version {version} does not exist in registry",
                    asset_id=str(asset_id),
                    version=version,
                )
            )
            return

        if asset.get("status") != "approved":
            errors.append(
                ValidationError(
                    code="SV-002",
                    path=path,
                    message=f"Asset {asset_id} version {version} is not approved (status: {asset.get('status')})",
                    asset_id=str(asset_id),
                    version=version,
                )
            )

    def _validate_constraint(
        self,
        errors: List[ValidationError],
        constraint: dict[str, Any],
        available_layers: List[str],
    ) -> None:
        """Validate a constraint references valid layers."""
        source = constraint.get("source_layer_id")
        target = constraint.get("target_layer_id")
        ctype = constraint.get("type", "")

        if source and source not in available_layers:
            errors.append(
                ValidationError(
                    code="SV-010",
                    path="constraints",
                    message=f"Constraint {ctype} references non-existent layer {source}",
                )
            )

        if target and target not in available_layers:
            errors.append(
                ValidationError(
                    code="SV-010",
                    path="constraints",
                    message=f"Constraint {ctype} references non-existent layer {target}",
                )
            )

    def _validate_audio_cue(
        self,
        errors: List[ValidationError],
        cue: dict[str, Any],
        scene_duration: int,
    ) -> None:
        """Validate an audio cue."""
        start = cue.get("start_frame", 0)
        duration = cue.get("duration_frames", 0)

        # SV-012: AUDIO_FRAME_RANGE_INVALID
        if start + duration > scene_duration:
            errors.append(
                ValidationError(
                    code="SV-012",
                    path="audio_cues",
                    message=f"Audio cue start_frame ({start}) + duration ({duration}) exceeds scene duration ({scene_duration})",
                )
            )


__all__ = ["ValidationRules", "ValidationResult", "ValidationError"]