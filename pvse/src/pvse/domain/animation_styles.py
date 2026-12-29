"""Animation Style System - Character creation with style presets and style library.

This module provides:
- AnimationStyleType: Enum of vector animation styles (simple, 2D, 3D, cutout, claymation, vector, motion graphics, whiteboard, silhouettes, etc.)
- Character: Model for characters with style-specific properties
- StylePreset: Pre-defined style configurations with renderer-specific settings
- StyleLibrary: Save/reuse styles across projects
- CharacterFactory: Create characters with style-specific defaults
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional, Set
from uuid import uuid4
from enum import Enum


class AnimationStyleType(Enum):
    """Supported vector animation styles."""
    
    # === Core Vector Styles ===
    VECTOR = "vector"                    # Clean vector graphics (SVG-based)
    MOTION_GRAPHICS = "motion_graphics"  # Motion design, kinetic typography
    
    # === 2D Animation Styles ===
    SIMPLE = "simple"                    # Minimal flat shapes, basic movement
    FLAT = "flat"                        # Flat design, solid colors, no gradients
    CUTOUT = "cutout"                    # Paper cutout / collage style
    WHITEBOARD = "whiteboard"            # Hand-drawn whiteboard animation
    SILHOUETTE = "silhouette"            # Solid black/color shapes only
    LINE_ART = "line_art"                # Line drawing, ink style
    
    # === 3D-ish / Hybrid Styles ===
    ISOMETRIC = "isometric"              # Isometric 2.5D
    CLAYMATION = "claymation"            # Stop-motion clay look (2D simulation)
    PAPER = "paper"                      # Paper texture, fold/crumple effects
    POP_UP = "pop_up"                    # Pop-up book style
    
    # === Specialized Styles ===
    CEL_SHADED = "cel_shaded"            # Anime/cel shading look
    WATERCOLOR = "watercolor"            # Watercolor painting style
    SKETCH = "sketch"                    # Rough pencil/charcoal sketch
    RETRO = "retro"                      # 80s/90s retro graphics
    GLITCH = "glitch"                    # Digital glitch effects
    NEON = "neon"                        # Neon sign / cyberpunk
    
    # === Abstract / Experimental ===
    ABSTRACT = "abstract"                # Geometric abstract shapes
    PARTICLE = "particle"                # Particle system based
    DATA_VIZ = "data_viz"                # Data visualization style

    # === Cinematic FX ===
    COSMIC_NEBULA = "cosmic_nebula"      # Deep-space gradients, nebula glow, starfield
    GLASS_MORPHISM = "glass_morphism"    # Frosted glass panels, chromatic light streaks
    LIQUID_GRADIENT = "liquid_gradient"  # Glossy 3D-looking gradient blobs with rim light
    RISOGRAPH = "risograph"              # Textured grain flat shapes, stippled print feel
    BOLD_ACTION = "bold_action"          # Flat bold shapes on painterly brush-textured ground
    
    @classmethod
    def get_categories(cls) -> Dict[str, List["AnimationStyleType"]]:
        """Get styles grouped by category."""
        return {
            "Core Vector": [cls.VECTOR, cls.MOTION_GRAPHICS],
            "2D Traditional": [cls.SIMPLE, cls.FLAT, cls.CUTOUT, cls.WHITEBOARD, cls.SILHOUETTE, cls.LINE_ART],
            "2.5D / Hybrid": [cls.ISOMETRIC, cls.CLAYMATION, cls.PAPER, cls.POP_UP],
            "Specialized": [cls.CEL_SHADED, cls.WATERCOLOR, cls.SKETCH, cls.RETRO, cls.GLITCH, cls.NEON],
            "Abstract": [cls.ABSTRACT, cls.PARTICLE, cls.DATA_VIZ],
            "Cinematic FX": [cls.COSMIC_NEBULA, cls.GLASS_MORPHISM, cls.LIQUID_GRADIENT, cls.RISOGRAPH, cls.BOLD_ACTION],
        }
    
    @classmethod
    def get_default_renderer(cls, style: "AnimationStyleType") -> str:
        """Get the recommended renderer for a style."""
        renderer_map = {
            # Remotion handles all 2D vector styles well
            cls.VECTOR: "remotion",
            cls.MOTION_GRAPHICS: "remotion",
            cls.SIMPLE: "remotion",
            cls.FLAT: "remotion",
            cls.CUTOUT: "remotion",
            cls.WHITEBOARD: "remotion",
            cls.SILHOUETTE: "remotion",
            cls.LINE_ART: "remotion",
            cls.CEL_SHADED: "remotion",
            cls.SKETCH: "remotion",
            cls.RETRO: "remotion",
            cls.GLITCH: "remotion",
            cls.NEON: "remotion",
            cls.ABSTRACT: "remotion",
            cls.PARTICLE: "remotion",
            cls.DATA_VIZ: "remotion",
            cls.RETRO: "remotion",
            cls.COSMIC_NEBULA: "remotion",
            cls.GLASS_MORPHISM: "remotion",
            cls.LIQUID_GRADIENT: "remotion",
            cls.RISOGRAPH: "remotion",
            cls.BOLD_ACTION: "remotion",
            
            # Blender for 3D-ish styles
            cls.ISOMETRIC: "blender",
            cls.CLAYMATION: "blender",
            cls.PAPER: "blender",
            cls.POP_UP: "blender",
            
            # Rive for interactive styles
            cls.WHITEBOARD: "rive",
        }
        return renderer_map.get(style, "remotion")


@dataclass
class StyleProperties:
    """Visual properties specific to an animation style."""
    
    # Color treatment
    use_gradients: bool = False
    use_textures: bool = False
    color_palette_type: str = "flat"  # flat, gradient, limited, full
    line_weight: float = 2.0
    line_style: str = "solid"  # solid, dashed, sketchy, brush
    
    # Shape treatment
    corner_radius: float = 0.0  # 0 = sharp, >0 = rounded
    use_shadows: bool = False
    shadow_style: str = "drop"  # drop, inner, long, none
    
    # Animation treatment
    easing_preset: str = "ease_in_out"
    frame_rate: int = 30
    use_smear_frames: bool = False
    use_squash_stretch: bool = False
    line_boil: bool = False  # Whiteboard/sketch line vibration
    
    # Style-specific
    texture_overlay: Optional[str] = None  # paper, canvas, noise, etc.
    grain_amount: float = 0.0
    vignette: bool = False
    
    # Renderer hints
    prefer_3d: bool = False
    use_meshes: bool = False
    use_particles: bool = False
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "use_gradients": self.use_gradients,
            "use_textures": self.use_textures,
            "color_palette_type": self.color_palette_type,
            "line_weight": self.line_weight,
            "line_style": self.line_style,
            "corner_radius": self.corner_radius,
            "use_shadows": self.use_shadows,
            "shadow_style": self.shadow_style,
            "easing_preset": self.easing_preset,
            "frame_rate": self.frame_rate,
            "use_smear_frames": self.use_smear_frames,
            "use_squash_stretch": self.use_squash_stretch,
            "line_boil": self.line_boil,
            "texture_overlay": self.texture_overlay,
            "grain_amount": self.grain_amount,
            "vignette": self.vignette,
            "prefer_3d": self.prefer_3d,
            "use_meshes": self.use_meshes,
            "use_particles": self.use_particles,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "StyleProperties":
        return cls(**{k: v for k, v in data.items() if hasattr(cls, k)})


@dataclass
class AnimationStylePreset:
    """A complete animation style preset with all settings."""
    
    preset_id: str = field(default_factory=lambda: str(uuid4()))
    name: str = ""
    description: str = ""
    style_type: AnimationStyleType = AnimationStyleType.VECTOR
    
    # Visual properties
    properties: StyleProperties = field(default_factory=StyleProperties)
    
    # Color palette (overrides VisualBible defaults)
    color_palette_override: Optional[Dict[str, Dict[str, str]]] = None
    
    # Typography overrides
    typography_override: Optional[Dict[str, Any]] = None
    
    # Camera preferences
    preferred_camera_types: List[str] = field(default_factory=list)
    preferred_movements: List[str] = field(default_factory=list)
    
    # Asset requirements
    requires_rigged_characters: bool = False
    requires_3d_assets: bool = False
    asset_complexity: str = "simple"  # simple, moderate, complex
    
    # Metadata
    tags: List[str] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    created_by: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "preset_id": self.preset_id,
            "name": self.name,
            "description": self.description,
            "style_type": self.style_type.value,
            "properties": self.properties.to_dict(),
            "color_palette_override": self.color_palette_override,
            "typography_override": self.typography_override,
            "preferred_camera_types": self.preferred_camera_types,
            "preferred_movements": self.preferred_movements,
            "requires_rigged_characters": self.requires_rigged_characters,
            "requires_3d_assets": self.requires_3d_assets,
            "asset_complexity": self.asset_complexity,
            "tags": self.tags,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "created_by": self.created_by,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AnimationStylePreset":
        preset = cls(
            preset_id=data.get("preset_id", str(uuid4())),
            name=data.get("name", ""),
            description=data.get("description", ""),
            style_type=AnimationStyleType(data.get("style_type", "vector")),
            properties=StyleProperties.from_dict(data.get("properties", {})),
            color_palette_override=data.get("color_palette_override"),
            typography_override=data.get("typography_override"),
            preferred_camera_types=data.get("preferred_camera_types", []),
            preferred_movements=data.get("preferred_movements", []),
            requires_rigged_characters=data.get("requires_rigged_characters", False),
            requires_3d_assets=data.get("requires_3d_assets", False),
            asset_complexity=data.get("asset_complexity", "simple"),
            tags=data.get("tags", []),
            created_at=data.get("created_at", ""),
            updated_at=data.get("updated_at", ""),
            created_by=data.get("created_by", ""),
        )
        return preset


# === Built-in Style Presets ===

def create_builtin_presets() -> List[AnimationStylePreset]:
    """Create all built-in style presets."""
    presets = []
    
    # Vector - Clean corporate
    presets.append(AnimationStylePreset(
        name="Clean Vector",
        description="Clean, professional vector graphics with flat colors and smooth motion",
        style_type=AnimationStyleType.VECTOR,
        properties=StyleProperties(
            use_gradients=False,
            use_textures=False,
            color_palette_type="flat",
            line_weight=2.0,
            line_style="solid",
            corner_radius=4.0,
            use_shadows=True,
            shadow_style="drop",
            easing_preset="ease_in_out",
        ),
        tags=["corporate", "clean", "professional"],
    ))
    
    # Motion Graphics - Kinetic typography
    presets.append(AnimationStylePreset(
        name="Kinetic Motion Graphics",
        description="Dynamic motion graphics with kinetic typography and shape transitions",
        style_type=AnimationStyleType.MOTION_GRAPHICS,
        properties=StyleProperties(
            use_gradients=True,
            use_textures=False,
            color_palette_type="gradient",
            line_weight=1.5,
            line_style="solid",
            corner_radius=0.0,
            use_shadows=False,
            easing_preset="spring",
            use_smear_frames=True,
            use_squash_stretch=True,
        ),
        preferred_camera_types=["orthographic", "perspective"],
        preferred_movements=["push_in", "slide", "rotate"],
        tags=["motion", "typography", "dynamic"],
    ))
    
    # Simple - Minimal
    presets.append(AnimationStylePreset(
        name="Simple Flat",
        description="Ultra-minimal flat design with basic shapes and movement",
        style_type=AnimationStyleType.SIMPLE,
        properties=StyleProperties(
            use_gradients=False,
            use_textures=False,
            color_palette_type="limited",
            line_weight=3.0,
            line_style="solid",
            corner_radius=0.0,
            use_shadows=False,
            easing_preset="linear",
        ),
        tags=["minimal", "simple", "flat"],
    ))
    
    # Flat Design
    presets.append(AnimationStylePreset(
        name="Flat Design",
        description="Modern flat design with solid colors and subtle shadows",
        style_type=AnimationStyleType.FLAT,
        properties=StyleProperties(
            use_gradients=False,
            use_textures=False,
            color_palette_type="flat",
            line_weight=2.0,
            line_style="solid",
            corner_radius=8.0,
            use_shadows=True,
            shadow_style="long",
            easing_preset="ease_out",
        ),
        tags=["flat", "modern", "ui"],
    ))
    
    # Cutout / Paper
    presets.append(AnimationStylePreset(
        name="Paper Cutout",
        description="Paper cutout/collage style with paper textures and slight imperfections",
        style_type=AnimationStyleType.CUTOUT,
        properties=StyleProperties(
            use_gradients=False,
            use_textures=True,
            color_palette_type="flat",
            line_weight=1.0,
            line_style="solid",
            corner_radius=0.0,
            use_shadows=True,
            shadow_style="drop",
            texture_overlay="paper",
            grain_amount=0.15,
            easing_preset="ease_in_out",
            line_boil=True,
        ),
        requires_rigged_characters=True,
        asset_complexity="moderate",
        tags=["paper", "cutout", "collage", "handmade"],
    ))
    
    # Whiteboard
    presets.append(AnimationStylePreset(
        name="Whiteboard Animation",
        description="Hand-drawn whiteboard style with marker lines and eraser effects",
        style_type=AnimationStyleType.WHITEBOARD,
        properties=StyleProperties(
            use_gradients=False,
            use_textures=True,
            color_palette_type="limited",
            line_weight=2.5,
            line_style="sketchy",
            corner_radius=0.0,
            use_shadows=False,
            texture_overlay="whiteboard",
            grain_amount=0.1,
            easing_preset="ease_in_out",
            line_boil=True,
        ),
        requires_rigged_characters=True,
        asset_complexity="moderate",
        tags=["whiteboard", "hand-drawn", "explainer"],
    ))
    
    # Silhouette
    presets.append(AnimationStylePreset(
        name="Silhouette",
        description="Solid black/color shapes only - dramatic high-contrast storytelling",
        style_type=AnimationStyleType.SILHOUETTE,
        properties=StyleProperties(
            use_gradients=False,
            use_textures=False,
            color_palette_type="monochrome",
            line_weight=0.0,
            line_style="none",
            corner_radius=0.0,
            use_shadows=False,
            easing_preset="ease_in_out",
        ),
        color_palette_override={"primary": {"base": "#000000"}, "secondary": {"base": "#FFFFFF"}},
        tags=["dramatic", "contrast", "storytelling"],
    ))
    
    # Line Art
    presets.append(AnimationStylePreset(
        name="Ink Line Art",
        description="Traditional ink line drawing with varying line weights",
        style_type=AnimationStyleType.LINE_ART,
        properties=StyleProperties(
            use_gradients=False,
            use_textures=True,
            color_palette_type="limited",
            line_weight=1.5,
            line_style="brush",
            corner_radius=0.0,
            use_shadows=False,
            texture_overlay="paper",
            grain_amount=0.05,
            line_boil=True,
        ),
        tags=["ink", "traditional", "artistic"],
    ))
    
    # Isometric
    presets.append(AnimationStylePreset(
        name="Isometric 2.5D",
        description="Isometric projection with 3D-like depth in 2D space",
        style_type=AnimationStyleType.ISOMETRIC,
        properties=StyleProperties(
            use_gradients=True,
            use_textures=False,
            color_palette_type="full",
            line_weight=1.5,
            line_style="solid",
            corner_radius=2.0,
            use_shadows=True,
            shadow_style="long",
            prefer_3d=True,
            use_meshes=True,
            easing_preset="ease_in_out",
        ),
        preferred_camera_types=["isometric"],
        requires_3d_assets=True,
        asset_complexity="complex",
        tags=["isometric", "2.5d", "3d-like"],
    ))
    
    # Claymation
    presets.append(AnimationStylePreset(
        name="Claymation",
        description="Stop-motion clay animation look with fingerprints and imperfections",
        style_type=AnimationStyleType.CLAYMATION,
        properties=StyleProperties(
            use_gradients=False,
            use_textures=True,
            color_palette_type="flat",
            line_weight=0.0,
            line_style="none",
            corner_radius=0.0,
            use_shadows=True,
            shadow_style="drop",
            texture_overlay="clay",
            grain_amount=0.2,
            use_smear_frames=True,
            use_squash_stretch=True,
            easing_preset="bounce",
        ),
        requires_rigged_characters=True,
        requires_3d_assets=True,
        asset_complexity="complex",
        tags=["clay", "stop-motion", "handmade"],
    ))
    
    # Paper Texture
    presets.append(AnimationStylePreset(
        name="Paper Craft",
        description="Paper texture with fold/crumple effects and paper shadows",
        style_type=AnimationStyleType.PAPER,
        properties=StyleProperties(
            use_gradients=False,
            use_textures=True,
            color_palette_type="flat",
            line_weight=1.0,
            line_style="solid",
            corner_radius=0.0,
            use_shadows=True,
            shadow_style="fold",
            texture_overlay="paper",
            grain_amount=0.25,
            vignette=True,
            easing_preset="ease_in_out",
        ),
        tags=["paper", "craft", "texture"],
    ))
    
    # Pop-up Book
    presets.append(AnimationStylePreset(
        name="Pop-Up Book",
        description="Pop-up book style with 3D paper elements that fold/unfold",
        style_type=AnimationStyleType.POP_UP,
        properties=StyleProperties(
            use_gradients=False,
            use_textures=True,
            color_palette_type="flat",
            line_weight=1.5,
            line_style="solid",
            corner_radius=0.0,
            use_shadows=True,
            shadow_style="fold",
            texture_overlay="paper",
            grain_amount=0.15,
            prefer_3d=True,
            use_meshes=True,
            easing_preset="spring",
        ),
        requires_3d_assets=True,
        asset_complexity="complex",
        tags=["popup", "book", "interactive"],
    ))
    
    # Cel Shaded (Anime)
    presets.append(AnimationStylePreset(
        name="Cel Shaded (Anime)",
        description="Anime-style cel shading with hard shadows and highlights",
        style_type=AnimationStyleType.CEL_SHADED,
        properties=StyleProperties(
            use_gradients=False,
            use_textures=False,
            color_palette_type="flat",
            line_weight=2.0,
            line_style="solid",
            corner_radius=0.0,
            use_shadows=True,
            shadow_style="hard",
            easing_preset="ease_in_out",
            use_smear_frames=True,
        ),
        requires_rigged_characters=True,
        asset_complexity="moderate",
        tags=["anime", "cel", "japanese"],
    ))
    
    # Watercolor
    presets.append(AnimationStylePreset(
        name="Watercolor",
        description="Soft watercolor painting with bleeding edges and paper texture",
        style_type=AnimationStyleType.WATERCOLOR,
        properties=StyleProperties(
            use_gradients=True,
            use_textures=True,
            color_palette_type="gradient",
            line_weight=1.0,
            line_style="brush",
            corner_radius=0.0,
            use_shadows=False,
            texture_overlay="watercolor_paper",
            grain_amount=0.3,
            easing_preset="ease_in_out",
        ),
        tags=["watercolor", "painting", "artistic", "soft"],
    ))
    
    # Sketch
    presets.append(AnimationStylePreset(
        name="Pencil Sketch",
        description="Rough pencil/charcoal sketch with visible strokes",
        style_type=AnimationStyleType.SKETCH,
        properties=StyleProperties(
            use_gradients=False,
            use_textures=True,
            color_palette_type="limited",
            line_weight=1.5,
            line_style="sketchy",
            corner_radius=0.0,
            use_shadows=False,
            texture_overlay="sketch_paper",
            grain_amount=0.2,
            line_boil=True,
            easing_preset="ease_in_out",
        ),
        tags=["sketch", "pencil", "rough", "concept"],
    ))
    
    # Retro / 8-bit
    presets.append(AnimationStylePreset(
        name="Retro Pixel",
        description="8-bit/16-bit retro game aesthetic with pixel art",
        style_type=AnimationStyleType.RETRO,
        properties=StyleProperties(
            use_gradients=False,
            use_textures=False,
            color_palette_type="limited",
            line_weight=1.0,
            line_style="solid",
            corner_radius=0.0,
            use_shadows=False,
            easing_preset="linear",
            prefer_3d=False,
            use_particles=True,
        ),
        tags=["retro", "pixel", "8bit", "gaming"],
    ))
    
    # Glitch
    presets.append(AnimationStylePreset(
        name="Digital Glitch",
        description="Digital glitch effects with RGB shift and scanlines",
        style_type=AnimationStyleType.GLITCH,
        properties=StyleProperties(
            use_gradients=True,
            use_textures=True,
            color_palette_type="full",
            line_weight=1.0,
            line_style="solid",
            corner_radius=0.0,
            use_shadows=False,
            texture_overlay="scanlines",
            grain_amount=0.4,
            easing_preset="linear",
            use_particles=True,
        ),
        tags=["glitch", "digital", "cyberpunk", "tech"],
    ))
    
    # Neon
    presets.append(AnimationStylePreset(
        name="Neon Cyberpunk",
        description="Neon glow effects with dark backgrounds and glow blooms",
        style_type=AnimationStyleType.NEON,
        properties=StyleProperties(
            use_gradients=True,
            use_textures=False,
            color_palette_type="gradient",
            line_weight=2.0,
            line_style="solid",
            corner_radius=0.0,
            use_shadows=True,
            shadow_style="glow",
            easing_preset="ease_out",
            vignette=True,
        ),
        color_palette_override={"primary": {"base": "#00FFFF"}, "secondary": {"base": "#FF00FF"}, "accent": {"base": "#FFFF00"}},
        tags=["neon", "cyberpunk", "glow", "dark"],
    ))
    
    # Abstract
    presets.append(AnimationStylePreset(
        name="Abstract Geometric",
        description="Pure geometric abstraction with shape morphing",
        style_type=AnimationStyleType.ABSTRACT,
        properties=StyleProperties(
            use_gradients=True,
            use_textures=False,
            color_palette_type="gradient",
            line_weight=2.0,
            line_style="solid",
            corner_radius=0.0,
            use_shadows=False,
            easing_preset="spring",
            use_particles=True,
        ),
        tags=["abstract", "geometric", "experimental"],
    ))
    
    # Particle
    presets.append(AnimationStylePreset(
        name="Particle System",
        description="Particle-based animation for organic effects",
        style_type=AnimationStyleType.PARTICLE,
        properties=StyleProperties(
            use_gradients=True,
            use_textures=False,
            color_palette_type="full",
            line_weight=0.5,
            line_style="none",
            corner_radius=0.0,
            use_shadows=False,
            use_particles=True,
            easing_preset="ease_in_out",
        ),
        requires_3d_assets=False,
        tags=["particle", "organic", "effects"],
    ))
    
    # Data Visualization
    presets.append(AnimationStylePreset(
        name="Data Visualization",
        description="Clean data viz with animated charts and graphs",
        style_type=AnimationStyleType.DATA_VIZ,
        properties=StyleProperties(
            use_gradients=False,
            use_textures=False,
            color_palette_type="categorical",
            line_weight=2.0,
            line_style="solid",
            corner_radius=4.0,
            use_shadows=True,
            shadow_style="drop",
            easing_preset="ease_out",
        ),
        tags=["data", "charts", "analytics", "infographic"],
    ))

    # Cosmic Nebula - deep-space gradients, glow and starfield
    presets.append(AnimationStylePreset(
        name="Cosmic Nebula",
        description="Deep-space gradients, nebula clouds, glow beam, starfield and lens flare.",
        style_type=AnimationStyleType.COSMIC_NEBULA,
        properties=StyleProperties(
            use_gradients=True,
            use_textures=True,
            color_palette_type="gradient",
            line_weight=1.0,
            line_style="solid",
            use_shadows=True,
            shadow_style="inner",
            easing_preset="ease_out",
            use_smear_frames=True,
            grain_amount=0.3,
            vignette=True,
        ),
        preferred_camera_types=["perspective", "orthographic"],
        preferred_movements=["push_in", "parallax", "orbit"],
        tags=["cosmic", "glow", "space", "cinematic"],
    ))

    # Glass Morphism - frosted glass panels and chromatic streaks
    presets.append(AnimationStylePreset(
        name="Glass Morphism",
        description="Frosted glass panels over chromatic light streaks, sparkles and soft glow.",
        style_type=AnimationStyleType.GLASS_MORPHISM,
        properties=StyleProperties(
            use_gradients=True,
            use_textures=True,
            color_palette_type="gradient",
            line_weight=1.0,
            line_style="solid",
            corner_radius=24.0,
            use_shadows=True,
            shadow_style="inner",
            easing_preset="ease_out",
            use_smear_frames=True,
            grain_amount=0.18,
            vignette=True,
        ),
        preferred_camera_types=["orthographic", "perspective"],
        preferred_movements=["push_in", "slide"],
        tags=["glass", "frosted", "gradient", "modern"],
    ))

    # Liquid Gradient - glossy 3D-looking blobs
    presets.append(AnimationStylePreset(
        name="Liquid Gradient",
        description="Glossy magenta-to-blue gradient blobs with rim light and soft depth.",
        style_type=AnimationStyleType.LIQUID_GRADIENT,
        properties=StyleProperties(
            use_gradients=True,
            use_textures=False,
            color_palette_type="gradient",
            line_weight=1.0,
            line_style="solid",
            corner_radius=64.0,
            use_shadows=True,
            shadow_style="inner",
            easing_preset="ease_out",
            use_smear_frames=True,
            grain_amount=0.2,
            vignette=True,
        ),
        preferred_camera_types=["perspective", "orthographic"],
        preferred_movements=["push_in", "parallax"],
        tags=["liquid", "gradient", "glossy", "3d-like"],
    ))

    # Risograph - textured grain flat illustration
    presets.append(AnimationStylePreset(
        name="Grainy Risograph",
        description="Textured flat shapes with stippled grain, soft pastel inks and print feel.",
        style_type=AnimationStyleType.RISOGRAPH,
        properties=StyleProperties(
            use_gradients=False,
            use_textures=True,
            color_palette_type="limited",
            line_weight=2.0,
            line_style="solid",
            corner_radius=12.0,
            use_shadows=False,
            easing_preset="spring",
            grain_amount=0.65,
            texture_overlay="grain",
        ),
        preferred_camera_types=["orthographic"],
        preferred_movements=["slide", "push_in"],
        tags=["grain", "texture", "pastel", "print"],
    ))

    # Bold Action - flat bold shapes on painterly brush ground
    presets.append(AnimationStylePreset(
        name="Bold Flat Action",
        description="Flat bold shapes on a painterly brush-textured ground with dramatic composition.",
        style_type=AnimationStyleType.BOLD_ACTION,
        properties=StyleProperties(
            use_gradients=False,
            use_textures=True,
            color_palette_type="limited",
            line_weight=4.0,
            line_style="solid",
            corner_radius=0.0,
            use_shadows=False,
            easing_preset="ease_out",
            use_smear_frames=True,
            use_squash_stretch=True,
            grain_amount=0.35,
            texture_overlay="brush",
            vignette=True,
        ),
        preferred_camera_types=["perspective", "orthographic"],
        preferred_movements=["push_in", "whip_pan", "slide"],
        tags=["flat", "bold", "action", "painterly"],
    ))

    return presets


# === Style Library ===

class StyleLibrary:
    """Library for saving, loading, and managing style presets."""
    
    def __init__(self, library_id: Optional[str] = None, name: str = "My Style Library"):
        self.library_id = library_id or str(uuid4())
        self.name = name
        self.presets: Dict[str, AnimationStylePreset] = {}
        self.created_at = datetime.now().isoformat()
        self.updated_at = datetime.now().isoformat()
        
        # Load built-in presets
        for preset in create_builtin_presets():
            self.presets[preset.preset_id] = preset
    
    def add_preset(self, preset: AnimationStylePreset) -> str:
        """Add a custom preset to the library."""
        self.presets[preset.preset_id] = preset
        self.updated_at = datetime.now().isoformat()
        return preset.preset_id
    
    def get_preset(self, preset_id: str) -> Optional[AnimationStylePreset]:
        return self.presets.get(preset_id)
    
    def get_preset_by_name(self, name: str) -> Optional[AnimationStylePreset]:
        for preset in self.presets.values():
            if preset.name == name:
                return preset
        return None
    
    def list_presets(self, style_type: Optional[AnimationStyleType] = None, tag: Optional[str] = None) -> List[AnimationStylePreset]:
        """List presets with optional filtering."""
        result = list(self.presets.values())
        if style_type:
            result = [p for p in result if p.style_type == style_type]
        if tag:
            result = [p for p in result if tag in p.tags]
        return result
    
    def get_categories(self) -> Dict[str, List[AnimationStylePreset]]:
        """Get presets grouped by style category."""
        cats = AnimationStyleType.get_categories()
        result = {}
        for cat_name, style_types in cats.items():
            result[cat_name] = [p for p in self.presets.values() if p.style_type in style_types]
        return result
    
    def update_preset(self, preset_id: str, updates: Dict[str, Any]) -> bool:
        """Update a preset with new values."""
        if preset_id not in self.presets:
            return False
        preset = self.presets[preset_id]
        for key, value in updates.items():
            if hasattr(preset, key):
                setattr(preset, key, value)
        preset.updated_at = datetime.now().isoformat()
        return True
    
    def delete_preset(self, preset_id: str) -> bool:
        """Delete a custom preset (built-in presets cannot be deleted)."""
        if preset_id in self.presets:
            # Check if built-in
            builtin_ids = {p.preset_id for p in create_builtin_presets()}
            if preset_id in builtin_ids:
                return False
            del self.presets[preset_id]
            self.updated_at = datetime.now().isoformat()
            return True
        return False
    
    def export_library(self) -> Dict[str, Any]:
        """Export library to JSON-serializable dict."""
        return {
            "library_id": self.library_id,
            "name": self.name,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "presets": {pid: p.to_dict() for pid, p in self.presets.items()},
        }
    
    @classmethod
    def import_library(cls, data: Dict[str, Any]) -> "StyleLibrary":
        """Import library from JSON data."""
        library = cls(library_id=data["library_id"], name=data["name"])
        library.created_at = data["created_at"]
        library.updated_at = data["updated_at"]
        library.presets = {pid: AnimationStylePreset.from_dict(pd) for pid, pd in data["presets"].items()}
        return library


# === Character Model ===

@dataclass
class Character:
    """A character with style-specific properties."""
    
    character_id: str = field(default_factory=lambda: str(uuid4()))
    project_id: str = ""
    name: str = ""
    display_name: str = ""
    description: str = ""
    
    # Style
    style_preset_id: Optional[str] = None
    style_override: Optional[StyleProperties] = None
    
    # Visual properties
    base_color: str = "#3B82F6"  # Default blue
    accent_color: str = "#FFFFFF"
    silhouette_color: str = "#000000"
    
    # Character specifics
    character_type: str = "humanoid"  # humanoid, animal, object, abstract
    body_type: str = "standard"  # standard, chibi, realistic, stylized
    height: str = "medium"  # short, medium, tall
    build: str = "average"  # thin, average, muscular, heavy
    
    # Rigging
    rig_type: str = "simple"  # none, simple, rigged, morph
    has_facial_rig: bool = False
    has_hand_rig: bool = False
    
    # Animation
    default_state: str = "idle"
    available_states: List[str] = field(default_factory=lambda: ["idle", "walk", "run", "speak", "gesture", "emote"])
    walk_cycle_frames: int = 12
    
    # Voice
    voice_preset: Optional[str] = None  # References audio_narration.CharacterVoice
    
    # Assets
    asset_references: Dict[str, str] = field(default_factory=dict)  # state -> asset_id:version
    
    # Metadata
    tags: List[str] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    created_by: str = ""
    
    def get_effective_style(self, style_library: StyleLibrary) -> StyleProperties:
        """Get effective style properties (preset + override)."""
        if self.style_preset_id:
            preset = style_library.get_preset(self.style_preset_id)
            if preset:
                base = preset.properties
                if self.style_override:
                    # Merge override with base
                    merged = StyleProperties(**base.to_dict())
                    override_dict = self.style_override.to_dict()
                    for k, v in override_dict.items():
                        setattr(merged, k, v)
                    return merged
                return base
        return StyleProperties()  # Default
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "character_id": self.character_id,
            "project_id": self.project_id,
            "name": self.name,
            "display_name": self.display_name,
            "description": self.description,
            "style_preset_id": self.style_preset_id,
            "style_override": self.style_override.to_dict() if self.style_override else None,
            "base_color": self.base_color,
            "accent_color": self.accent_color,
            "silhouette_color": self.silhouette_color,
            "character_type": self.character_type,
            "body_type": self.body_type,
            "height": self.height,
            "build": self.build,
            "rig_type": self.rig_type,
            "has_facial_rig": self.has_facial_rig,
            "has_hand_rig": self.has_hand_rig,
            "default_state": self.default_state,
            "available_states": self.available_states,
            "walk_cycle_frames": self.walk_cycle_frames,
            "voice_preset": self.voice_preset,
            "asset_references": self.asset_references,
            "tags": self.tags,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "created_by": self.created_by,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Character":
        char = cls(
            character_id=data.get("character_id", str(uuid4())),
            project_id=data.get("project_id", ""),
            name=data.get("name", ""),
            display_name=data.get("display_name", ""),
            description=data.get("description", ""),
            style_preset_id=data.get("style_preset_id"),
            base_color=data.get("base_color", "#3B82F6"),
            accent_color=data.get("accent_color", "#FFFFFF"),
            silhouette_color=data.get("silhouette_color", "#000000"),
            character_type=data.get("character_type", "humanoid"),
            body_type=data.get("body_type", "standard"),
            height=data.get("height", "medium"),
            build=data.get("build", "average"),
            rig_type=data.get("rig_type", "simple"),
            has_facial_rig=data.get("has_facial_rig", False),
            has_hand_rig=data.get("has_hand_rig", False),
            default_state=data.get("default_state", "idle"),
            available_states=data.get("available_states", ["idle", "walk", "run", "speak", "gesture", "emote"]),
            walk_cycle_frames=data.get("walk_cycle_frames", 12),
            voice_preset=data.get("voice_preset"),
            asset_references=data.get("asset_references", {}),
            tags=data.get("tags", []),
            created_at=data.get("created_at", ""),
            updated_at=data.get("updated_at", ""),
            created_by=data.get("created_by", ""),
        )
        if data.get("style_override"):
            char.style_override = StyleProperties.from_dict(data["style_override"])
        return char


# === Character Factory ===

class CharacterFactory:
    """Factory for creating characters with style-specific defaults."""
    
    def __init__(self, style_library: StyleLibrary):
        self.style_library = style_library
        self._body_type_defaults: Dict[str, Dict[str, Any]] = {
            "standard": {"height": "medium", "build": "average", "walk_cycle_frames": 12},
            "chibi": {"height": "short", "build": "heavy", "walk_cycle_frames": 8},
            "realistic": {"height": "tall", "build": "average", "walk_cycle_frames": 16},
            "stylized": {"height": "medium", "build": "thin", "walk_cycle_frames": 10},
        }
    
    def create_character(
        self,
        project_id: str,
        name: str,
        display_name: str,
        style_preset: AnimationStylePreset,
        character_type: str = "humanoid",
        body_type: str = "standard",
        base_color: str = "#3B82F6",
        created_by: str = "",
        **kwargs: Any,
    ) -> Character:
        """Create a new character with style-specific defaults."""
        body_defaults = self._body_type_defaults.get(body_type, self._body_type_defaults["standard"])
        
        # Determine rig type based on style
        preset = style_preset
        rig_type = "rigged" if preset.requires_rigged_characters else "simple"
        if rig_type == "rigged" and body_type == "chibi":
            rig_type = "simple"  # Chibi usually simpler
        
        char = Character(
            project_id=project_id,
            name=name.lower().replace(" ", "_"),
            display_name=display_name,
            description=kwargs.get("description", ""),
            style_preset_id=preset.preset_id,
            base_color=base_color,
            character_type=character_type,
            body_type=body_type,
            height=body_defaults["height"],
            build=body_defaults["build"],
            rig_type=rig_type,
            has_facial_rig=preset.requires_rigged_characters and body_type != "chibi",
            has_hand_rig=preset.requires_rigged_characters and body_type in ("standard", "realistic"),
            walk_cycle_frames=body_defaults["walk_cycle_frames"],
            created_by=kwargs.get("created_by", ""),
            tags=kwargs.get("tags", []) + [preset.style_type.value],
        )
        return char
    
    def create_from_template(
        self,
        project_id: str,
        template_name: str,
        style_preset_name: str,
        customizations: Optional[Dict[str, Any]] = None
    ) -> Character:
        """Create character from a named template."""
        preset = self.style_library.get_preset_by_name(style_preset_name)
        if not preset:
            raise ValueError(f"Style preset not found: {style_preset_name}")
        
        customizations = customizations or {}
        
        # Extract known params to avoid duplicates
        base_color = customizations.pop("base_color", "#3B82F6")
        body_type = customizations.pop("body_type", "standard")
        character_type = customizations.pop("character_type", "humanoid")
        
        return self.create_character(
            project_id=project_id,
            name=customizations.get("name", template_name.lower().replace(" ", "_")),
            display_name=customizations.get("display_name", template_name),
            style_preset=preset,
            character_type=character_type,
            body_type=body_type,
            base_color=base_color,
            created_by=customizations.get("created_by", ""),
            **customizations
        )
    
    def get_recommended_presets(self, character_type: str, body_type: str) -> List[AnimationStylePreset]:
        """Get recommended style presets for a character type/body type."""
        all_presets = list(self.style_library.presets.values())
        
        # Score presets
        scored = []
        for preset in all_presets:
            score = 0
            if character_type == "humanoid" and preset.requires_rigged_characters:
                score += 10
            elif character_type == "abstract" and not preset.requires_rigged_characters:
                score += 10
            if body_type == "chibi" and preset.style_type in (AnimationStyleType.SIMPLE, AnimationStyleType.CLAYMATION):
                score += 5
            if body_type == "realistic" and preset.style_type in (AnimationStyleType.CEL_SHADED, AnimationStyleType.ISOMETRIC):
                score += 5
            scored.append((score, preset))
        
        scored.sort(key=lambda x: x[0], reverse=True)
        return [p for _, p in scored[:5]]


# === Style Application to Visual Bible ===

def apply_style_to_visual_bible(visual_bible: Any, preset: AnimationStylePreset) -> None:
    """Apply a style preset to a Visual Bible, updating its properties."""
    props = preset.properties
    
    # Update color palette if overridden
    # color_palette_override expects format: {"primary": {"hero_red": "#FF0000"}, "secondary": {"accent_green": "#00FF00"}}
    if preset.color_palette_override:
        for category, colors in preset.color_palette_override.items():
            if hasattr(visual_bible.color_palette, category):
                category_dict = getattr(visual_bible.color_palette, category)
                if isinstance(category_dict, dict):
                    category_dict.update(colors)
    
    # Update typography if overridden
    if preset.typography_override:
        for key, value in preset.typography_override.items():
            if hasattr(visual_bible.typography, key):
                setattr(visual_bible.typography, key, value)
    
    # Update strokes
    visual_bible.strokes.weights["default"] = props.line_weight
    visual_bible.strokes.dash_patterns["default"] = [5, 5] if props.line_style == "dashed" else []
    
    # Update easing
    visual_bible.easing.presets["style_default"] = _easing_to_curve(props.easing_preset)
    
    # Update camera grammar
    visual_bible.camera_grammar.shot_types["style_preferred"] = preset.preferred_camera_types
    visual_bible.camera_grammar.movement_rules["style_preferred"] = preset.preferred_movements
    
    # Store style reference
    visual_bible.change_log.append({
        "action": "apply_style",
        "style_preset": preset.name,
        "style_type": preset.style_type.value,
        "timestamp": datetime.now().isoformat(),
    })


def _easing_to_curve(easing_name: str) -> List[float]:
    """Convert easing name to cubic-bezier curve."""
    curves = {
        "linear": [0.0, 0.0, 1.0, 1.0],
        "ease_in": [0.4, 0.0, 1.0, 1.0],
        "ease_out": [0.0, 0.0, 0.2, 1.0],
        "ease_in_out": [0.4, 0.0, 0.2, 1.0],
        "spring": [0.68, -0.55, 0.265, 1.55],
        "bounce": [0.68, -0.55, 0.265, 1.55],
        "ease_in": [0.4, 0.0, 1.0, 1.0],
        "ease_out": [0.0, 0.0, 0.2, 1.0],
    }
    return curves.get(easing_name, [0.4, 0.0, 0.2, 1.0])


__all__ = [
    "AnimationStyleType",
    "StyleProperties",
    "AnimationStylePreset",
    "StyleLibrary",
    "Character",
    "CharacterFactory",
    "create_builtin_presets",
    "apply_style_to_visual_bible",
]