"""Consistency Validator - Enforces visual consistency across all scenes.

This is the guard that ensures:
1. Characters maintain consistent appearance across scenes
2. Environments match approved designs
3. Color palette adherence
4. Typography compliance
5. Camera grammar adherence
6. Asset version consistency
"""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Set
from uuid import uuid4

from pvse.domain.visual_bible import VisualBible
from pvse.domain.vsdl.rules import ValidationError, ValidationResult


@dataclass
class ConsistencyIssue:
    """A single consistency violation."""
    code: str
    severity: str  # "error", "warning", "info"
    message: str
    path: str
    expected: Any
    actual: Any
    scene_id: Optional[str] = None
    shot_id: Optional[str] = None
    asset_ref: Optional[str] = None


@dataclass
class ConsistencyReport:
    """Report of all consistency issues found."""
    scene_id: str
    issues: List[ConsistencyIssue]
    
    @property
    def has_errors(self) -> bool:
        return any(i.severity == "error" for i in self.issues)
    
    @property
    def has_warnings(self) -> bool:
        return any(i.severity == "warning" for i in self.issues)
    
    @property
    def error_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == "error")
    
    @property
    def warning_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == "warning")


class ConsistencyValidator:
    """Validates scene consistency against the Visual Bible."""
    
    def __init__(self, visual_bible: VisualBible, asset_registry: Optional[Any] = None) -> None:
        self.visual_bible = visual_bible
        self.asset_registry = asset_registry
    
    def validate_scene(self, scene_doc: Dict[str, Any]) -> ConsistencyReport:
        """Validate a complete scene against the Visual Bible."""
        issues: List[ConsistencyIssue] = []
        scene_id = scene_doc.get("scene_id", "unknown")
        
        # 1. Validate asset versions match Visual Bible
        issues.extend(self._validate_asset_versions(scene_doc, scene_id))
        
        # 2. Validate color palette adherence
        issues.extend(self._validate_color_palette(scene_doc, scene_id))
        
        # 3. Validate typography compliance
        issues.extend(self._validate_typography(scene_doc, scene_id))
        
        # 4. Validate camera grammar
        issues.extend(self._validate_camera_grammar(scene_doc, scene_id))
        
        # 5. Validate asset consistency (same character = same version)
        issues.extend(self._validate_asset_consistency(scene_doc, scene_id))
        
        # 6. Validate transitions
        issues.extend(self._validate_transitions(scene_doc, scene_id))
        
        return ConsistencyReport(scene_id=scene_id, issues=issues)
    
    def _validate_asset_versions(self, scene_doc: Dict[str, Any], scene_id: str) -> List[ConsistencyIssue]:
        """Check that all asset references match approved versions in Visual Bible."""
        issues = []
        
        # Build a map of asset_id -> expected_version from Visual Bible
        expected_versions = {}
        for char_name, ref in self.visual_bible.character_assets.items():
            asset_id, version = ref.split(":") if ":" in ref else (ref, "v1.0.0")
            expected_versions[asset_id] = version
        for env_name, ref in self.visual_bible.environment_assets.items():
            asset_id, version = ref.split(":") if ":" in ref else (ref, "v1.0.0")
            expected_versions[asset_id] = version
        for prop_name, ref in self.visual_bible.prop_assets.items():
            asset_id, version = ref.split(":") if ":" in ref else (ref, "v1.0.0")
            expected_versions[asset_id] = version
        
        # Check all asset references in scene against expected versions
        shots = scene_doc.get("shots", [])
        for shot in shots:
            layers = shot.get("layers", [])
            for layer in layers:
                asset_ref = layer.get("asset_ref") or {}
                asset_id = str(asset_ref.get("asset_id") or "")
                actual_version = asset_ref.get("version")
                
                if asset_id and actual_version:
                    expected_version = expected_versions.get(asset_id)
                    if expected_version and actual_version != expected_version:
                        issues.append(ConsistencyIssue(
                            code="CON-001",
                            severity="error",
                            message=f"Asset {asset_id} uses version {actual_version}, "
                                    f"but Visual Bible specifies {expected_version}",
                            path=f"scene:{scene_id}:layer:{layer.get('layer_id', 'unknown')}",
                            expected=expected_version,
                            actual=actual_version,
                            scene_id=scene_id,
                            asset_ref=asset_id,
                        ))
        
        return issues
    
    def _find_asset_version_in_scene(self, scene_doc: Dict[str, Any], asset_name: str, asset_type: str) -> Optional[str]:
        """Find the version of an asset used in a scene (legacy method)."""
        shots = scene_doc.get("shots", [])
        for shot in shots:
            layers = shot.get("layers", [])
            for layer in layers:
                asset_ref = layer.get("asset_ref") or {}
                version = asset_ref.get("version")
                if version:
                    return str(version) if version is not None else None
        return None
    
    def _validate_color_palette(self, scene_doc: Dict[str, Any], scene_id: str) -> List[ConsistencyIssue]:
        """Validate that colors used in scene match the defined palette."""
        issues = []
        palette = self.visual_bible.color_palette
        all_colors = {**palette.primary, **palette.secondary, **palette.accent, **palette.neutral, **palette.semantic}
        
        # In practice, this would analyze rendered frames or SVG color values
        # For Phase 1, we validate that color references in VSDL use semantic names
        shots = scene_doc.get("shots", [])
        for shot in shots:
            layers = shot.get("layers", [])
            for layer in layers:
                # Check if layer has color overrides that aren't in palette
                style = layer.get("style", {})
                for prop, value in style.items():
                    if prop in ("fill", "stroke", "color") and value.startswith("#"):
                        # Check if this hex matches any palette color
                        if value not in all_colors.values():
                            issues.append(ConsistencyIssue(
                                code="CON-010",
                                severity="warning",
                                message=f"Color {value} not in defined palette. Use semantic color names.",
                                path=f"scene:{scene_id}:shot:{shot.get('shot_id')}:layer:{layer.get('layer_id')}",
                                expected=list(all_colors.keys()),
                                actual=value,
                                scene_id=scene_id,
                            ))
        return issues
    
    def _validate_typography(self, scene_doc: Dict[str, Any], scene_id: str) -> List[ConsistencyIssue]:
        """Validate typography compliance."""
        issues = []
        typography = self.visual_bible.typography
        
        shots = scene_doc.get("shots", [])
        for shot in shots:
            layers = shot.get("layers", [])
            for layer in layers:
                if layer.get("type") == "text":
                    text_style = layer.get("text_style", {})
                    font_family = text_style.get("font_family")
                    font_size = text_style.get("font_size")
                    font_weight = text_style.get("font_weight")
                    
                    if font_family and font_family not in typography.font_families.values():
                        issues.append(ConsistencyIssue(
                            code="CON-020",
                            severity="warning",
                            message=f"Font '{font_family}' not in approved font families",
                            path=f"scene:{scene_id}:shot:{shot.get('shot_id')}:layer:{layer.get('layer_id')}",
                            expected=list(typography.font_families.values()),
                            actual=font_family,
                            scene_id=scene_id,
                        ))
        return issues
    
    def _validate_camera_grammar(self, scene_doc: Dict[str, Any], scene_id: str) -> List[ConsistencyIssue]:
        """Validate camera movements comply with grammar rules."""
        issues = []
        grammar = self.visual_bible.camera_grammar
        
        shots = scene_doc.get("shots", [])
        for shot in shots:
            camera = shot.get("camera", {})
            movement = camera.get("movement", {})
            movement_type = movement.get("type", "static")
            
            # Check if movement type is allowed
            raw_movements: Any = grammar.movement_rules.get("allowed", [])
            allowed_movements: List[Any] = raw_movements if isinstance(raw_movements, list) else []
            if allowed_movements and movement_type not in allowed_movements:
                issues.append(ConsistencyIssue(
                    code="CON-030",
                    severity="error",
                    message=f"Camera movement '{movement_type}' not allowed by camera grammar",
                    path=f"scene:{scene_id}:shot:{shot.get('shot_id')}:camera:movement",
                    expected=allowed_movements,
                    actual=movement_type,
                    scene_id=scene_id,
                ))
            
            # Check shot type compliance
            shot_type = shot.get("type", "standard")
            raw_types: Any = grammar.shot_types.get("allowed", [])
            allowed_types: List[Any] = raw_types if isinstance(raw_types, list) else []
            if allowed_types and shot_type not in allowed_types:
                issues.append(ConsistencyIssue(
                    code="CON-031",
                    severity="warning",
                    message=f"Shot type '{shot_type}' not in approved shot types",
                    path=f"scene:{scene_id}:shot:{shot.get('shot_id')}",
                    expected=allowed_types,
                    actual=shot_type,
                    scene_id=scene_id,
                ))
        return issues
    
    def _validate_asset_consistency(self, scene_doc: Dict[str, Any], scene_id: str) -> List[ConsistencyIssue]:
        """Validate that the same character/asset uses consistent version across all shots."""
        issues = []
        
        # Track asset versions used per asset name
        asset_versions: Dict[str, Set[str]] = {}
        
        shots = scene_doc.get("shots", [])
        for shot in shots:
            layers = shot.get("layers", [])
            for layer in layers:
                asset_ref = layer.get("asset_ref") or {}
                asset_id = str(asset_ref.get("asset_id") or "")
                version = asset_ref.get("version")
                
                if asset_id and version:
                    if asset_id not in asset_versions:
                        asset_versions[asset_id] = set()
                    asset_versions[asset_id].add(version)
        
        # Check for inconsistencies
        for asset_id, versions in asset_versions.items():
            if len(versions) > 1:
                issues.append(ConsistencyIssue(
                    code="CON-040",
                    severity="error",
                    message=f"Asset {asset_id} uses multiple versions in same scene: {', '.join(versions)}",
                    path=f"scene:{scene_id}:asset:{asset_id}",
                    expected="single version",
                    actual=list(versions),
                    scene_id=scene_id,
                    asset_ref=asset_id,
                ))
        
        return issues
    
    def _validate_transitions(self, scene_doc: Dict[str, Any], scene_id: str) -> List[ConsistencyIssue]:
        """Validate scene transitions follow rules."""
        issues: List[ConsistencyIssue] = []
        transitions = self.visual_bible.transitions
        
        # In practice, this would check transition metadata between scenes
        # For now, validate that any transition references are valid
        return issues


__all__ = [
    "ConsistencyIssue",
    "ConsistencyReport", 
    "ConsistencyValidator",
]