"""Visual Bible - The canonical reference for all visual decisions.

This is the single source of truth for visual consistency. Every character,
environment, prop, and stylistic decision is defined here and versioned.
Changes require explicit approval and propagate to dependent scenes.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import uuid4
import json


@dataclass
class ColorPalette:
    """Defined color palette with semantic names."""
    primary: Dict[str, str] = field(default_factory=dict)      # {"hero_blue": "#1E3A8A"}
    secondary: Dict[str, str] = field(default_factory=dict)
    accent: Dict[str, str] = field(default_factory=dict)
    neutral: Dict[str, str] = field(default_factory=dict)      # {"gray_100": "#F3F4F6"}
    semantic: Dict[str, str] = field(default_factory=dict)     # {"danger": "#DC2626"}


@dataclass
class TypographySpec:
    """Typography specifications."""
    font_families: Dict[str, str] = field(default_factory=dict)  # {"heading": "Inter", "body": "Inter"}
    scale: Dict[str, Dict[str, Any]] = field(default_factory=dict)  # {"h1": {"size": 48, "weight": 700}}
    line_heights: Dict[str, float] = field(default_factory=dict)


@dataclass
class StrokeSpec:
    """Stroke/line weight specifications."""
    weights: Dict[str, float] = field(default_factory=dict)  # {"hairline": 0.5, "normal": 2, "bold": 4}
    dash_patterns: Dict[str, List[float]] = field(default_factory=dict)


@dataclass
class EasingSpec:
    """Animation easing specifications."""
    presets: Dict[str, List[float]] = field(default_factory=dict)  # {"standard": [0.4, 0, 0.2, 1]}


@dataclass
class CameraGrammar:
    """Cinematic camera rules."""
    shot_types: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    movement_rules: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    composition_guides: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TransitionRules:
    """Scene transition rules."""
    allowed: Dict[str, List[str]] = field(default_factory=dict)  # {"cut": ["dissolve", "fade"]}
    durations: Dict[str, float] = field(default_factory=dict)


@dataclass
class VisualBible:
    """The canonical Visual Bible - single source of truth for visual consistency."""
    
    # Identity
    bible_id: str = field(default_factory=lambda: str(uuid4()))
    project_id: str = ""
    version: str = "v1.0.0"
    status: str = "draft"  # draft, review, approved, deprecated
    
    # Core specifications
    color_palette: ColorPalette = field(default_factory=ColorPalette)
    typography: TypographySpec = field(default_factory=TypographySpec)
    strokes: StrokeSpec = field(default_factory=StrokeSpec)
    easing: EasingSpec = field(default_factory=EasingSpec)
    camera_grammar: CameraGrammar = field(default_factory=CameraGrammar)
    transitions: TransitionRules = field(default_factory=TransitionRules)
    
    # Asset references (canonical versions)
    character_assets: Dict[str, str] = field(default_factory=dict)    # {"arjuna": "asset_id:v1.2.0"}
    environment_assets: Dict[str, str] = field(default_factory=dict)
    prop_assets: Dict[str, str] = field(default_factory=dict)
    
    # Metadata
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    approved_by: Optional[str] = None
    approved_at: Optional[str] = None
    change_log: List[Dict[str, Any]] = field(default_factory=list)
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "bible_id": self.bible_id,
            "project_id": self.project_id,
            "version": self.version,
            "status": self.status,
            "color_palette": self.color_palette.__dict__,
            "typography": self.typography.__dict__,
            "strokes": self.strokes.__dict__,
            "easing": self.easing.__dict__,
            "camera_grammar": self.camera_grammar.__dict__,
            "transitions": self.transitions.__dict__,
            "character_assets": self.character_assets,
            "environment_assets": self.environment_assets,
            "prop_assets": self.prop_assets,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "approved_by": self.approved_by,
            "approved_at": self.approved_at,
            "change_log": self.change_log,
        }
    
    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "VisualBible":
        bible = cls(
            bible_id=data.get("bible_id", str(uuid4())),
            project_id=data.get("project_id", ""),
            version=data.get("version", "v1.0.0"),
            status=data.get("status", "draft"),
        )
        bible.color_palette = ColorPalette(**data.get("color_palette", {}))
        bible.typography = TypographySpec(**data.get("typography", {}))
        bible.strokes = StrokeSpec(**data.get("strokes", {}))
        bible.easing = EasingSpec(**data.get("easing", {}))
        bible.camera_grammar = CameraGrammar(**data.get("camera_grammar", {}))
        bible.transitions = TransitionRules(**data.get("transitions", {}))
        bible.character_assets = data.get("character_assets", {})
        bible.environment_assets = data.get("environment_assets", {})
        bible.prop_assets = data.get("prop_assets", {})
        bible.created_at = data.get("created_at", "")
        bible.updated_at = data.get("updated_at", "")
        bible.approved_by = data.get("approved_by")
        bible.approved_at = data.get("approved_at")
        bible.change_log = data.get("change_log", [])
        return bible


@dataclass
class StyleProfile:
    """A named style profile that can be applied to scenes/projects."""
    profile_id: str = field(default_factory=lambda: str(uuid4()))
    name: str = ""
    description: str = ""
    visual_bible: VisualBible = field(default_factory=VisualBible)
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())


__all__ = [
    "ColorPalette",
    "TypographySpec", 
    "StrokeSpec",
    "EasingSpec",
    "CameraGrammar",
    "TransitionRules",
    "VisualBible",
    "StyleProfile",
]