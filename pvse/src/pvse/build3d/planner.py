"""Building Studio planner: catalog, question layers, plan builder, rule checks, preview."""

from __future__ import annotations

import math
from typing import Any, Callable

from pvse.build3d import sun as solar
from pvse.build3d.models import (
    FACING_DEGREES,
    BuildingBrief,
    BuildingElement,
    ConstructionPlan,
    Grid,
    StageSpec,
)
from pvse.line.models import Issue

FPS = 24
SLAB_THICKNESS_M = 0.15
COLUMN_SIZE_M = 0.30
BEAM_DEPTH_M = 0.30
BEAM_WIDTH_M = 0.25
FOOTING_SIZE_M = 1.20
FOOTING_HEIGHT_M = 0.50
PCC_THICKNESS_M = 0.10
DOOR_HEIGHT_M = 2.10
WINDOW_SILL_M = 0.90
WINDOW_HEIGHT_M = 1.20
MIN_CLEAR_HEIGHT_M = 2.40

CATALOG: list[dict[str, Any]] = [
    {"key": "plot_width_m", "label": "Plot width (m)", "default": 12.0, "min": 6.0, "max": 60.0},
    {"key": "plot_depth_m", "label": "Plot depth (m)", "default": 10.0, "min": 6.0, "max": 60.0},
    {"key": "plot_shape", "label": "Plot shape", "default": "rectangle", "options": ["rectangle", "custom"]},
    {"key": "floors", "label": "Floors", "default": 5, "min": 1, "max": 12},
    {"key": "floor_height_m", "label": "Floor height (m)", "default": 3.2, "min": 2.55, "max": 5.0},
    {"key": "bay_width_m", "label": "Column bay width (m)", "default": 4.0, "min": 2.5, "max": 6.0},
    {"key": "bay_depth_m", "label": "Column bay depth (m)", "default": 4.0, "min": 2.5, "max": 6.0},
    {"key": "structure", "label": "Structure", "default": "rcc_frame", "options": ["rcc_frame", "load_bearing", "steel_frame"]},
    {"key": "brick_length_mm", "label": "Brick length (mm)", "default": 230, "min": 120, "max": 400},
    {"key": "brick_width_mm", "label": "Brick width (mm)", "default": 115, "min": 50, "max": 300},
    {"key": "brick_height_mm", "label": "Brick height (mm)", "default": 75, "min": 40, "max": 150},
    {"key": "wall_thickness_m", "label": "Wall thickness (m, blank = brick length)", "default": None, "min": 0.10, "max": 0.45},
    {"key": "mortar_mm", "label": "Mortar joint (mm)", "default": 10, "min": 5, "max": 25},
    {"key": "facing", "label": "House faces", "default": "N", "options": list(FACING_DEGREES)},
    {"key": "sun_time", "label": "Sunlight", "default": "morning", "options": ["morning", "noon", "afternoon", "evening"]},
    {"key": "latitude_deg", "label": "Latitude (°)", "default": 23.5, "min": -60.0, "max": 60.0},
    {"key": "unit_system", "label": "Units", "default": "metric", "options": ["metric", "imperial"]},
    {"key": "finish", "label": "Finish", "default": "plaster", "options": ["plaster", "paint", "tile", "plain"]},
    {"key": "palette", "label": "Look", "default": "daylight", "options": ["daylight", "dusk", "blueprint"]},
    {"key": "duration_seconds", "label": "Video length (s)", "default": 24.0, "min": 10.0, "max": 120.0},
    {"key": "workers", "label": "Workers on site", "default": 4, "min": 0, "max": 12},
    {"key": "xray", "label": "X-ray walls (see structure inside)", "default": "off", "options": ["off", "on"]},
    {"key": "ghost", "label": "Ghost previous stage while building", "default": "off", "options": ["off", "on"]},
]

QUESTIONS: list[dict[str, Any]] = [
    {
        "layer": 0,
        "id": "plot",
        "questions": [
            {"key": "plot_width_m", "question": "Plot width in metres", "default": 12.0, "min": 6.0, "max": 60.0},
            {"key": "plot_depth_m", "question": "Plot depth in metres", "default": 10.0, "min": 6.0, "max": 60.0},
            {
                "key": "plot_shape",
                "question": "Plot shape (rectangle, or custom with corner points in plot_vertices_m)",
                "default": "rectangle",
                "options": ["rectangle", "custom"],
            },
            {
                "key": "facing",
                "question": "Which direction does the front of the house face?",
                "default": "N",
                "options": list(FACING_DEGREES),
            },
            {
                "key": "sun_time",
                "question": "Sunlight for the render",
                "default": "morning",
                "options": ["morning", "noon", "afternoon", "evening"],
            },
            {"key": "latitude_deg", "question": "Site latitude (degrees)", "default": 23.5, "min": -60.0, "max": 60.0},
        ],
    },
    {
        "layer": 1,
        "id": "structure",
        "questions": [
            {"key": "floors", "question": "Number of floors", "default": 5, "min": 1, "max": 12},
            {"key": "floor_height_m", "question": "Floor to floor height (m)", "default": 3.2, "min": 2.55, "max": 5.0},
            {"key": "bay_width_m", "question": "Column bay width (m)", "default": 4.0, "min": 2.5, "max": 6.0},
            {"key": "bay_depth_m", "question": "Column bay depth (m)", "default": 4.0, "min": 2.5, "max": 6.0},
            {"key": "structure", "question": "Structure type", "default": "rcc_frame", "options": ["rcc_frame", "load_bearing", "steel_frame"]},
        ],
    },
    {
        "layer": 2,
        "id": "materials",
        "questions": [
            {"key": "brick_length_mm", "question": "Brick length (mm)", "default": 230, "min": 120, "max": 400},
            {"key": "brick_width_mm", "question": "Brick width (mm)", "default": 115, "min": 50, "max": 300},
            {"key": "brick_height_mm", "question": "Brick height (mm)", "default": 75, "min": 40, "max": 150},
            {"key": "mortar_mm", "question": "Mortar joint (mm)", "default": 10, "min": 5, "max": 25},
            {
                "key": "wall_thickness_m",
                "question": "Wall thickness (m, blank = brick length)",
                "default": None,
                "min": 0.10,
                "max": 0.45,
            },
        ],
    },
    {
        "layer": 0,
        "id": "platform",
        "questions": [
            {
                "key": "platform",
                "question": "Where will you publish this video?",
                "default": "all",
                "options": ["all", "youtube", "youtube_shorts", "tiktok", "instagram_reels", "facebook", "linkedin", "x"],
            },
            {
                "key": "accept_platform_advice",
                "question": "Apply the platform recommendations (length, first 3-second hook)?",
                "default": "yes",
                "options": ["yes", "no"],
            },
        ],
    },
    {
        "layer": 3,
        "id": "finishes",
        "questions": [
            {"key": "finish", "question": "Finish", "default": "plaster", "options": ["plaster", "paint", "tile", "plain"]},
            {"key": "palette", "question": "Look", "default": "daylight", "options": ["daylight", "dusk", "blueprint"]},
            {"key": "xray", "question": "X-ray walls (see structure inside)", "default": "off", "options": ["off", "on"]},
            {"key": "ghost", "question": "Ghost previous stage while building", "default": "off", "options": ["off", "on"]},
        ],
    },
    {
        "layer": 4,
        "id": "render",
        "questions": [
            {"key": "duration_seconds", "question": "Video length (s)", "default": 24.0, "min": 10.0, "max": 120.0},
            {
                "key": "resolution",
                "question": "Video resolution",
                "default": "preview",
                "options": ["480p", "720p", "1080p", "1440p", "2160p", "fullhd", "hd", "preview", "custom"],
            },
            {"key": "workers", "question": "Workers on site", "default": 4, "min": 0, "max": 12},
            {"key": "fps", "question": "Frames per second", "default": FPS, "fixed": True},
        ],
    },
]

MATERIALS = {
    "earth": "#5a4632",
    "pcc": "#c4c8cc",
    "concrete": "#9aa0a6",
    "brick": "#b4553a",
    "plaster": "#e8e0d0",
    "paint": "#d9e2ec",
    "tile": "#8c7b6b",
    "roof": "#6b7280",
    "steel": "#7c8a99",
    "wood": "#8b5e3c",
    "glass": "#7fb3d5",
    "door": "#7c4a26",
    "window": "#9fd0e8",
    "eave": "#c9c4b8",
    "grill": "#3f464e",
    "lighting": "#ffe08a",
    "electrical": "#d94f3d",
    "electric_unit": "#7d8590",
    "plumbing": "#3d8fd9",
    "duct": "#8e99a4",
    "drain": "#6b4f3a",
    "water": "#3aa7c9",
    "gas": "#e0a417",
    "overhead_tank": "#2f7d5a",
}

COLOR_MATERIALS: list[dict[str, str]] = [
    {"key": "earth", "label": "Excavated soil", "group": "raw", "default": MATERIALS["earth"]},
    {"key": "pcc", "label": "PCC base", "group": "raw", "default": MATERIALS["pcc"]},
    {"key": "concrete", "label": "Concrete (footing/column/slab)", "group": "raw", "default": MATERIALS["concrete"]},
    {"key": "brick", "label": "Brick", "group": "raw", "default": MATERIALS["brick"]},
    {"key": "plaster", "label": "Plaster", "group": "raw", "default": MATERIALS["plaster"]},
    {"key": "paint", "label": "Paint", "group": "raw", "default": MATERIALS["paint"]},
    {"key": "tile", "label": "Floor tile", "group": "raw", "default": MATERIALS["tile"]},
    {"key": "roof", "label": "Roof / parapet", "group": "raw", "default": MATERIALS["roof"]},
    {"key": "steel", "label": "Steel", "group": "raw", "default": MATERIALS["steel"]},
    {"key": "wood", "label": "Wood", "group": "raw", "default": MATERIALS["wood"]},
    {"key": "glass", "label": "Glass", "group": "raw", "default": MATERIALS["glass"]},
    {"key": "door", "label": "Door", "group": "service", "default": MATERIALS["door"]},
    {"key": "window", "label": "Window", "group": "service", "default": MATERIALS["window"]},
    {"key": "eave", "label": "Eave / sunshade", "group": "service", "default": MATERIALS["eave"]},
    {"key": "grill", "label": "Grill", "group": "service", "default": MATERIALS["grill"]},
    {"key": "lighting", "label": "Lighting", "group": "service", "default": MATERIALS["lighting"]},
    {"key": "electrical", "label": "Electrical conduit", "group": "service", "default": MATERIALS["electrical"]},
    {"key": "electric_unit", "label": "Electric meter / DB", "group": "service", "default": MATERIALS["electric_unit"]},
    {"key": "plumbing", "label": "Plumbing line", "group": "service", "default": MATERIALS["plumbing"]},
    {"key": "duct", "label": "Duct", "group": "service", "default": MATERIALS["duct"]},
    {"key": "drain", "label": "Drain / septic tank", "group": "service", "default": MATERIALS["drain"]},
    {"key": "water", "label": "Water storage / harvesting", "group": "service", "default": MATERIALS["water"]},
    {"key": "gas", "label": "Gas pipeline", "group": "service", "default": MATERIALS["gas"]},
    {"key": "overhead_tank", "label": "Overhead tank", "group": "service", "default": MATERIALS["overhead_tank"]},
]

SWATCHES: list[str] = [
    "#b4553a", "#d97706", "#eab308", "#65a30d", "#0d9488", "#0ea5e9",
    "#2563eb", "#4f46e5", "#7c3aed", "#c026d3", "#e11d48", "#7c4a26",
    "#9aa0a6", "#e8e0d0", "#ffffff", "#111827",
]

SWATCH_OPTIONS: list[dict[str, str]] = [
    {"value": "#b4553a", "label": "Brick red"},
    {"value": "#d97706", "label": "Burnt orange"},
    {"value": "#eab308", "label": "Golden yellow"},
    {"value": "#65a30d", "label": "Leaf green"},
    {"value": "#0d9488", "label": "Teal"},
    {"value": "#0ea5e9", "label": "Sky blue"},
    {"value": "#2563eb", "label": "Royal blue"},
    {"value": "#4f46e5", "label": "Indigo"},
    {"value": "#7c3aed", "label": "Violet"},
    {"value": "#c026d3", "label": "Magenta"},
    {"value": "#e11d48", "label": "Crimson"},
    {"value": "#7c4a26", "label": "Walnut"},
    {"value": "#9aa0a6", "label": "Concrete grey"},
    {"value": "#e8e0d0", "label": "Warm cream"},
    {"value": "#ffffff", "label": "Pure white"},
    {"value": "#111827", "label": "Charcoal"},
]

MATERIAL_PRESETS: list[dict[str, Any]] = [
    {
        "id": "standard",
        "label": "Standard build",
        "description": "Balanced default colours for every raw material.",
        "colors": {key: MATERIALS[key] for key in ("earth", "pcc", "concrete", "brick", "plaster", "paint", "tile", "roof", "steel", "wood", "glass")},
    },
    {
        "id": "warm_earth",
        "label": "Warm earth",
        "description": "Earthy soil, terracotta brick and cream plaster.",
        "colors": {
            "earth": "#6b4f3a", "pcc": "#c4c8cc", "concrete": "#a89f94", "brick": "#b4553a",
            "plaster": "#eadfce", "paint": "#e7d7c4", "tile": "#8c7b6b", "roof": "#6b7280",
            "steel": "#6b7280", "wood": "#8b5e3c", "glass": "#9cc7d9",
        },
    },
    {
        "id": "modern_grey",
        "label": "Modern grey",
        "description": "Cool grey concrete, white plaster and pale blue glass.",
        "colors": {
            "earth": "#4b5563", "pcc": "#d1d5db", "concrete": "#9ca3af", "brick": "#6b7280",
            "plaster": "#f3f4f6", "paint": "#cbd5e1", "tile": "#4b5563", "roof": "#374151",
            "steel": "#4b5563", "wood": "#9a7b5f", "glass": "#bae6fd",
        },
    },
    {
        "id": "coastal",
        "label": "Coastal",
        "description": "Sand walls, teal roof and light timber.",
        "colors": {
            "earth": "#7c6a56", "pcc": "#d6d3d1", "concrete": "#a8a29e", "brick": "#e7b9a7",
            "plaster": "#f5f5f4", "paint": "#dbeafe", "tile": "#d6d3d1", "roof": "#0f766e",
            "steel": "#64748b", "wood": "#b08d6a", "glass": "#bfe3ef",
        },
    },
    {
        "id": "heritage",
        "label": "Heritage",
        "description": "Red brick, ivory plaster and a dark tiled roof.",
        "colors": {
            "earth": "#5a4632", "pcc": "#cfd4d8", "concrete": "#9aa0a6", "brick": "#9f3a24",
            "plaster": "#f0e6d2", "paint": "#efe4cc", "tile": "#7c4a32", "roof": "#5b3a2e",
            "steel": "#52525b", "wood": "#7c4a26", "glass": "#a5c9d6",
        },
    },
    {
        "id": "monochrome",
        "label": "Monochrome study",
        "description": "Greyscale massing model for early-stage reviews.",
        "colors": {
            "earth": "#57534e", "pcc": "#d6d3d1", "concrete": "#a8a29e", "brick": "#78716c",
            "plaster": "#f5f5f4", "paint": "#e7e5e4", "tile": "#78716c", "roof": "#44403c",
            "steel": "#57534e", "wood": "#78716c", "glass": "#d6d3d1",
        },
    },
]

# House services and fixtures. Each can be set by type, units and colour.
# unit options: count (pieces; 0 = automatic), metres (total run length), litres (tank size).
SERVICE_CATALOG: list[dict[str, Any]] = [
    {
        "key": "door",
        "label": "Doors",
        "group": "fixtures",
        "stage": "fixtures",
        "material": "door",
        "description": "Main and floor entry doors fitted in door openings.",
        "types": [
            {"id": "wooden_panel", "label": "Wooden panel"},
            {"id": "flush", "label": "Flush door"},
            {"id": "steel", "label": "Steel door"},
            {"id": "glass_sliding", "label": "Glass sliding"},
        ],
        "default_type": "wooden_panel",
        "units_hint": "Number of doors (0 = one per floor)",
        "default_units": 0,
        "unit_options": ["count"],
        "default_color": MATERIALS["door"],
    },
    {
        "key": "window",
        "label": "Windows",
        "group": "fixtures",
        "stage": "fixtures",
        "material": "window",
        "description": "Window panes fitted in wall openings.",
        "types": [
            {"id": "sliding_aluminium", "label": "Sliding aluminium"},
            {"id": "casement_wood", "label": "Casement wood"},
            {"id": "fixed_glass", "label": "Fixed glass"},
            {"id": "louver", "label": "Louver"},
        ],
        "default_type": "sliding_aluminium",
        "units_hint": "Number of windows (0 = all openings)",
        "default_units": 0,
        "unit_options": ["count"],
        "default_color": MATERIALS["window"],
    },
    {
        "key": "eave",
        "label": "Eaves / sunshades",
        "group": "fixtures",
        "stage": "fixtures",
        "material": "eave",
        "description": "Overhead chajja projecting over doors and windows.",
        "types": [
            {"id": "concrete", "label": "RCC concrete"},
            {"id": "metal_sheet", "label": "Metal sheet"},
            {"id": "polycarbonate", "label": "Polycarbonate"},
        ],
        "default_type": "concrete",
        "units_hint": "Number of sunshades (0 = all openings)",
        "default_units": 0,
        "unit_options": ["count"],
        "default_color": MATERIALS["eave"],
    },
    {
        "key": "grill",
        "label": "Grills",
        "group": "fixtures",
        "stage": "fixtures",
        "material": "grill",
        "description": "Security grills over window and door openings.",
        "types": [
            {"id": "steel", "label": "MS steel bars"},
            {"id": "stainless", "label": "Stainless steel"},
            {"id": "wrought_iron", "label": "Wrought iron"},
            {"id": "mesh", "label": "Wire mesh frame"},
        ],
        "default_type": "steel",
        "units_hint": "Number of cooled grills (0 = all windows)",
        "default_units": 0,
        "unit_options": ["count"],
        "default_color": MATERIALS["grill"],
    },
    {
        "key": "lighting",
        "label": "Lighting",
        "group": "fixtures",
        "stage": "fixtures",
        "material": "lighting",
        "description": "Ceiling and wall lights fitted on each floor.",
        "types": [
            {"id": "ceiling_led", "label": "Ceiling LED"},
            {"id": "wall_sconce", "label": "Wall sconce"},
            {"id": "outdoor_flood", "label": "Outdoor flood"},
            {"id": "solar_street", "label": "Solar street light"},
        ],
        "default_type": "ceiling_led",
        "units_hint": "Number of lights (0 = two per floor)",
        "default_units": 0,
        "unit_options": ["count"],
        "default_color": MATERIALS["lighting"],
    },
    {
        "key": "electrical",
        "label": "Electrical lines",
        "group": "mep",
        "stage": "mep",
        "material": "electrical",
        "description": "Concealed conduits: riser and ceiling run on every floor.",
        "types": [
            {"id": "concealed_pvc", "label": "Concealed PVC"},
            {"id": "surface_pvc", "label": "Surface PVC"},
            {"id": "armoured", "label": "Armoured cable"},
        ],
        "default_type": "concealed_pvc",
        "units_hint": "Switch points per floor (0 = two)",
        "default_units": 0,
        "unit_options": ["count", "metres"],
        "default_color": MATERIALS["electrical"],
    },
    {
        "key": "electric_unit",
        "label": "Electric units (meter / DB)",
        "group": "mep",
        "stage": "mep",
        "material": "electric_unit",
        "description": "Energy meter, distribution board or solar inverter box.",
        "types": [
            {"id": "single_phase_meter", "label": "Single-phase meter"},
            {"id": "three_phase_meter", "label": "Three-phase meter"},
            {"id": "db_board", "label": "Distribution board"},
            {"id": "solar_inverter", "label": "Solar inverter"},
        ],
        "default_type": "single_phase_meter",
        "units_hint": "Number of units",
        "default_units": 1,
        "unit_options": ["count"],
        "default_color": MATERIALS["electric_unit"],
    },
    {
        "key": "plumbing",
        "label": "Plumbing lines",
        "group": "mep",
        "stage": "mep",
        "material": "plumbing",
        "description": "Water supply riser and branch line on every floor.",
        "types": [
            {"id": "cpvc_concealed", "label": "CPVC concealed"},
            {"id": "ppr_surface", "label": "PPR surface"},
            {"id": "copper", "label": "Copper"},
        ],
        "default_type": "cpvc_concealed",
        "units_hint": "Pipe length in metres (0 = riser + branch per floor)",
        "default_units": 0,
        "unit_options": ["count", "metres"],
        "default_color": MATERIALS["plumbing"],
    },
    {
        "key": "duct",
        "label": "Ducts",
        "group": "mep",
        "stage": "mep",
        "material": "duct",
        "description": "AC duct, kitchen exhaust chimney or service shaft.",
        "types": [
            {"id": "ac_duct", "label": "AC duct"},
            {"id": "kitchen_exhaust", "label": "Kitchen exhaust chimney"},
            {"id": "service_shaft", "label": "Service shaft"},
        ],
        "default_type": "ac_duct",
        "units_hint": "Number of shafts (0 = one per floor)",
        "default_units": 0,
        "unit_options": ["count"],
        "default_color": MATERIALS["duct"],
    },
    {
        "key": "drain",
        "label": "Drain and septic tank",
        "group": "mep",
        "stage": "mep",
        "material": "drain",
        "description": "Soil drain pipe and septic tank or soak pit.",
        "types": [
            {"id": "septic_tank", "label": "Septic tank"},
            {"id": "soak_pit", "label": "Soak pit"},
            {"id": "sewer_connection", "label": "Sewer connection"},
        ],
        "default_type": "septic_tank",
        "units_hint": "Tank capacity in litres (0 = 2000 L)",
        "default_units": 0,
        "unit_options": ["litres"],
        "default_color": MATERIALS["drain"],
    },
    {
        "key": "water_storage",
        "label": "Water collection and storage",
        "group": "mep",
        "stage": "mep",
        "material": "water",
        "description": "Underground sump, rainwater harvesting pit or storage tank.",
        "types": [
            {"id": "underground_sump", "label": "Underground sump"},
            {"id": "rainwater_harvesting", "label": "Rainwater harvesting pit"},
            {"id": "storage_tank", "label": "Storage tank"},
        ],
        "default_type": "underground_sump",
        "units_hint": "Capacity in litres (0 = 1000 L)",
        "default_units": 0,
        "unit_options": ["litres"],
        "default_color": MATERIALS["water"],
    },
    {
        "key": "gas_pipeline",
        "label": "Gas pipeline",
        "group": "mep",
        "stage": "mep",
        "material": "gas",
        "description": "Gas riser along the outer wall and cylinder bank or PNG line.",
        "types": [
            {"id": "lpg_pipe", "label": "LPG pipe"},
            {"id": "png_pipe", "label": "PNG pipe"},
            {"id": "cylinder_bank", "label": "Cylinder bank"},
        ],
        "default_type": "lpg_pipe",
        "units_hint": "Number of cylinders (0 = one)",
        "default_units": 0,
        "unit_options": ["count"],
        "default_color": MATERIALS["gas"],
    },
    {
        "key": "overhead_tank",
        "label": "Overhead tank",
        "group": "fixtures",
        "stage": "fixtures",
        "material": "overhead_tank",
        "description": "Roof water tank on a pedestal.",
        "types": [
            {"id": "plastic_tank", "label": "Plastic tank"},
            {"id": "concrete_tank", "label": "Concrete tank"},
            {"id": "stainless", "label": "Stainless steel"},
        ],
        "default_type": "plastic_tank",
        "units_hint": "Capacity in litres (0 = 1000 L)",
        "default_units": 0,
        "unit_options": ["litres"],
        "default_color": MATERIALS["overhead_tank"],
    },
]

SERVICE_BY_KEY: dict[str, dict[str, Any]] = {item["key"]: item for item in SERVICE_CATALOG}


def effective_materials(brief: BuildingBrief) -> dict[str, str]:
    """Default palette merged with user-chosen material colours and service colours."""
    palette = dict(MATERIALS)
    for name, color in brief.colors.items():
        if name in palette:
            palette[name] = color
    for key, spec in brief.services.items():
        entry = SERVICE_BY_KEY.get(key)
        if entry and spec.color:
            palette[entry["material"]] = spec.color
    return palette

PALETTE_BACKGROUNDS = {
    "daylight": (135, 190, 235),
    "dusk": (40, 44, 70),
    "blueprint": (12, 28, 48),
}


def course_height_m(brief: BuildingBrief) -> float:
    return (brief.brick_height_mm + brief.mortar_mm) / 1000.0


def courses_for_floor(brief: BuildingBrief) -> int:
    usable = brief.floor_height_m - SLAB_THICKNESS_M
    return max(1, int(math.floor(usable / course_height_m(brief) + 1e-9)))


def _grid(brief: BuildingBrief) -> Grid:
    bays_x = max(1, round(brief.plot_width_m / brief.bay_width_m))
    bays_z = max(1, round(brief.plot_depth_m / brief.bay_depth_m))
    return Grid(
        bays_x=bays_x,
        bays_z=bays_z,
        spacing_x_m=round(brief.plot_width_m / bays_x, 4),
        spacing_z_m=round(brief.plot_depth_m / bays_z, 4),
        columns_x=bays_x + 1,
        columns_z=bays_z + 1,
    )


def _panel_openings(
    brief: BuildingBrief, floor: int, side: str, bay: int, panel_len: float
) -> list[tuple[float, float, float, float]]:
    """Openings as (centre along panel, width, sill, height)."""
    openings: list[tuple[float, float, float, float]] = []
    if floor == 0 and side == "front" and bay == 0:
        door_w = min(1.1, max(0.8, panel_len - 0.5))
        openings.append((0.0, door_w, 0.0, DOOR_HEIGHT_M))
        return openings
    window_w = min(1.5, max(0.8, panel_len * 0.5))
    if panel_len - window_w >= 0.5:
        openings.append((0.0, window_w, WINDOW_SILL_M, WINDOW_HEIGHT_M))
    return openings


def _solid_spans(
    length: float,
    openings: list[tuple[float, float, float, float]],
    y0: float,
    y1: float,
    base: float,
) -> list[tuple[float, float]]:
    """Solid spans along a panel (centred on 0) outside openings overlapping y0..y1."""
    blocked: list[tuple[float, float]] = []
    for centre, ow, sill, oh in openings:
        oy0 = base + sill
        oy1 = oy0 + oh
        if y0 < oy1 - 1e-9 and y1 > oy0 + 1e-9:
            blocked.append((max(-length / 2.0, centre - ow / 2.0), min(length / 2.0, centre + ow / 2.0)))
    spans: list[tuple[float, float]] = []
    cursor = -length / 2.0
    for b0, b1 in sorted(blocked):
        if b0 - cursor > 0.01:
            spans.append((cursor, b0))
        cursor = max(cursor, b1)
    if length / 2.0 - cursor > 0.01:
        spans.append((cursor, length / 2.0))
    return spans


def _vertical_breaks(openings: list[tuple[float, float, float, float]], usable: float) -> list[float]:
    values = {0.0, usable}
    for _centre, _ow, sill, oh in openings:
        for y in (sill, sill + oh):
            if 0.0 < y < usable:
                values.add(y)
    return sorted(values)


def _wall_panels(grid: Grid) -> list[tuple[str, int, float]]:
    panels: list[tuple[str, int, float]] = []
    for bay in range(grid.bays_x):
        panels.append(("front", bay, grid.spacing_x_m))
        panels.append(("back", bay, grid.spacing_x_m))
    for bay in range(grid.bays_z):
        panels.append(("left", bay, grid.spacing_z_m))
        panels.append(("right", bay, grid.spacing_z_m))
    return panels


def build_plan(brief: BuildingBrief, title: str | None = None) -> ConstructionPlan:
    if brief.plot_shape == "custom" and brief.plot_vertices_m:
        return _build_custom_plan(brief, title)
    grid = _grid(brief)
    w, d = brief.plot_width_m, brief.plot_depth_m
    th = brief.wall_thickness
    course_h = course_height_m(brief)
    brick_h = max(0.03, course_h - brief.mortar_mm / 1000.0)
    courses = courses_for_floor(brief)
    usable = brief.floor_height_m - SLAB_THICKNESS_M
    elements: list[BuildingElement] = []
    stages: list[StageSpec] = []
    counter = {"n": 0}
    opening_records: list[dict[str, Any]] = []

    def add(
        kind: str,
        stage: str,
        pos: tuple[float, float, float],
        size: tuple[float, float, float],
        material: str,
        floor: int | None = None,
        rotation_y: float = 0.0,
    ) -> None:
        counter["n"] += 1
        elements.append(
            BuildingElement(
                id=f"e{counter['n']:04d}",
                kind=kind,
                stage=stage,
                position=(round(pos[0], 4), round(pos[1], 4), round(pos[2], 4)),
                size=(round(size[0], 4), round(size[1], 4), round(size[2], 4)),
                material=material,
                rotation_y=round(rotation_y, 2),
                floor=floor,
            )
        )

    xs = [-w / 2 + i * grid.spacing_x_m for i in range(grid.columns_x)]
    zs = [-d / 2 + j * grid.spacing_z_m for j in range(grid.columns_z)]

    # Stage 1: excavation
    add("excavation", "site", (0, -0.25, 0), (w, 0.5, d), "earth")
    stages.append(StageSpec(id="site", label="Excavation", day_start=1, day_end=2, kinds=["excavation"]))

    # Stage 2: foundation
    foundation_days = 4
    add("pcc", "foundation", (0, -0.15, 0), (w + 0.4, PCC_THICKNESS_M, d + 0.4), "pcc")
    for x in xs:
        for z in zs:
            add("footing", "foundation", (x, -0.45, z), (FOOTING_SIZE_M, FOOTING_HEIGHT_M, FOOTING_SIZE_M), "concrete")
    plinth_y = 0.0
    for x in xs:
        add("plinth_beam", "foundation", (x, plinth_y, 0), (0.25, 0.30, d), "concrete")
    for z in zs:
        add("plinth_beam", "foundation", (0, plinth_y, z), (w, 0.30, 0.25), "concrete")
    stages.append(
        StageSpec(
            id="foundation",
            label="PCC, footings and plinth beam",
            day_start=3,
            day_end=2 + foundation_days,
            kinds=["pcc", "footing", "plinth_beam"],
        )
    )
    day = 2 + foundation_days

    for floor in range(brief.floors):
        base = floor * brief.floor_height_m
        slab_y = base + brief.floor_height_m - SLAB_THICKNESS_M
        structure_id = f"floor{floor + 1}_structure"
        walls_id = f"floor{floor + 1}_walls"
        finish_id = f"floor{floor + 1}_finish"

        for x in xs:
            for z in zs:
                add(
                    "column",
                    structure_id,
                    (x, base + (brief.floor_height_m - SLAB_THICKNESS_M) / 2, z),
                    (COLUMN_SIZE_M, brief.floor_height_m - SLAB_THICKNESS_M, COLUMN_SIZE_M),
                    "steel" if brief.structure == "steel_frame" else "concrete",
                    floor,
                )
        for z in zs:
            for i in range(grid.bays_x):
                add(
                    "beam",
                    structure_id,
                    (xs[i] + grid.spacing_x_m / 2, slab_y, z),
                    (grid.spacing_x_m - COLUMN_SIZE_M, BEAM_DEPTH_M, BEAM_WIDTH_M),
                    "steel" if brief.structure == "steel_frame" else "concrete",
                    floor,
                )
        for x in xs:
            for j in range(grid.bays_z):
                add(
                    "beam",
                    structure_id,
                    (x, slab_y, zs[j] + grid.spacing_z_m / 2),
                    (BEAM_WIDTH_M, BEAM_DEPTH_M, grid.spacing_z_m - COLUMN_SIZE_M),
                    "steel" if brief.structure == "steel_frame" else "concrete",
                    floor,
                )
        add("slab", structure_id, (0, slab_y + SLAB_THICKNESS_M / 2, 0), (w + 0.3, SLAB_THICKNESS_M, d + 0.3), "concrete", floor)
        stages.append(
            StageSpec(
                id=structure_id,
                label=f"Floor {floor + 1}: columns, beams and slab",
                day_start=day + 1,
                day_end=day + 5,
                kinds=["column", "beam", "slab"],
                floor=floor,
            )
        )
        day += 5

        wall_bottom = base + SLAB_THICKNESS_M
        for side, bay, panel_len in _wall_panels(grid):
            if side in ("front", "back"):
                cx = xs[bay] + grid.spacing_x_m / 2
                cz = (d / 2 - th / 2) if side == "front" else (-d / 2 + th / 2)
                panel_size = (panel_len, brick_h, th)
                panel_dir = (1.0, 0.0)
                normal = (0.0, 1.0) if side == "front" else (0.0, -1.0)
                rot = 0.0
            else:
                cx = (-w / 2 + th / 2) if side == "left" else (w / 2 - th / 2)
                cz = zs[bay] + grid.spacing_z_m / 2
                panel_size = (th, brick_h, panel_len)
                panel_dir = (0.0, 1.0)
                normal = (-1.0, 0.0) if side == "left" else (1.0, 0.0)
                rot = -90.0
            openings = _panel_openings(brief, floor, side, bay, panel_len)
            for centre, ow, sill, oh in openings:
                opening_records.append(
                    {
                        "floor": floor,
                        "kind": "door" if sill == 0 else "window",
                        "cx": cx + panel_dir[0] * centre,
                        "cz": cz + panel_dir[1] * centre,
                        "dir": panel_dir,
                        "normal": normal,
                        "width": ow,
                        "sill": sill,
                        "height": oh,
                        "base": wall_bottom,
                        "rot": rot,
                    }
                )
            for c in range(courses):
                y0 = wall_bottom + c * course_h
                for u0, u1 in _solid_spans(panel_len, openings, y0, y0 + course_h, wall_bottom):
                    mid = (u0 + u1) / 2.0
                    width = u1 - u0
                    pos = (cx + panel_dir[0] * mid, y0 + brick_h / 2, cz + panel_dir[1] * mid)
                    size = (width, brick_h, th) if side in ("front", "back") else (th, brick_h, width)
                    add("wall", walls_id, pos, size, "brick", floor)
            for centre, ow, sill, oh in openings:
                oy = wall_bottom + sill + oh + 0.10
                if side in ("front", "back"):
                    add("lintel", walls_id, (cx, oy, cz), (ow + 0.3, 0.2, th + 0.04), "concrete", floor)
                else:
                    add("lintel", walls_id, (cx, oy, cz), (th + 0.04, 0.2, ow + 0.3), "concrete", floor)
        stages.append(
            StageSpec(
                id=walls_id,
                label=f"Floor {floor + 1}: brick walls",
                day_start=day + 1,
                day_end=day + 8,
                kinds=["wall", "lintel"],
                floor=floor,
            )
        )
        day += 8

        if brief.finish != "plain":
            material = {"plaster": "plaster", "paint": "paint", "tile": "tile"}[brief.finish]
            for side, bay, panel_len in _wall_panels(grid):
                if side in ("front", "back"):
                    cx = xs[bay] + grid.spacing_x_m / 2
                    cz = (d / 2 + 0.02) if side == "front" else (-d / 2 - 0.02)
                    pdir = (1.0, 0.0)
                else:
                    cx = (-w / 2 - 0.02) if side == "left" else (w / 2 + 0.02)
                    cz = zs[bay] + grid.spacing_z_m / 2
                    pdir = (0.0, 1.0)
                openings = _panel_openings(brief, floor, side, bay, panel_len)
                breaks = _vertical_breaks(openings, usable)
                for ya, yb in zip(breaks, breaks[1:]):
                    for u0, u1 in _solid_spans(panel_len, openings, wall_bottom + ya, wall_bottom + yb, wall_bottom):
                        mid = (u0 + u1) / 2.0
                        width = u1 - u0
                        px = cx + pdir[0] * mid
                        pz = cz + pdir[1] * mid
                        if side in ("front", "back"):
                            add("finish", finish_id, (px, wall_bottom + (ya + yb) / 2, pz), (width, yb - ya, 0.04), material, floor)
                        else:
                            add("finish", finish_id, (px, wall_bottom + (ya + yb) / 2, pz), (0.04, yb - ya, width), material, floor)
        add("floor_finish", finish_id, (0, base + SLAB_THICKNESS_M + 0.02, 0), (w - 0.2, 0.04, d - 0.2), "tile", floor)
        stages.append(
            StageSpec(
                id=finish_id,
                label=f"Floor {floor + 1}: plaster and floor finish",
                day_start=day + 1,
                day_end=day + 4,
                kinds=["finish", "floor_finish"],
                floor=floor,
            )
        )
        day += 4

    top = brief.floors * brief.floor_height_m
    for side, bay, panel_len in _wall_panels(grid):
        if side in ("front", "back"):
            cx = xs[bay] + grid.spacing_x_m / 2
            cz = (d / 2 - th / 2) if side == "front" else (-d / 2 + th / 2)
            add("parapet", "roof", (cx, top + 0.25, cz), (panel_len, 0.5, th), "brick")
        else:
            cx = (-w / 2 + th / 2) if side == "left" else (w / 2 - th / 2)
            cz = zs[bay] + grid.spacing_z_m / 2
            add("parapet", "roof", (cx, top + 0.25, cz), (th, 0.5, panel_len), "brick")
    stages.append(
        StageSpec(id="roof", label="Roof parapet", day_start=day + 1, day_end=day + 3, kinds=["parapet"])
    )
    day += 3

    day = _append_services(brief, grid, xs, zs, w, d, th, top, opening_records, add, stages, day)

    return _finalize_plan(title, brief, grid, stages, elements, day, course_h, courses, top, w, d, th)


def check_plan(plan: ConstructionPlan) -> list[Issue]:
    brief = plan.brief
    grid = plan.grid
    issues: list[Issue] = []
    if brief.floor_height_m - SLAB_THICKNESS_M < MIN_CLEAR_HEIGHT_M:
        issues.append(
            Issue(
                code="clear_height",
                field="floor_height_m",
                message=f"Clear height is {(brief.floor_height_m - SLAB_THICKNESS_M) * 1000:.0f} mm (must be >= {MIN_CLEAR_HEIGHT_M * 1000:.0f} mm).",
                hint=f"Use a floor height of at least {MIN_CLEAR_HEIGHT_M + SLAB_THICKNESS_M:.2f} m.",
            )
        )
    if not 2.5 <= grid.spacing_x_m <= 6.0 or not 2.5 <= grid.spacing_z_m <= 6.0:
        issues.append(
            Issue(
                code="bay_size",
                field="bay_width_m",
                message=f"Bay spacing is {grid.spacing_x_m:.2f} m x {grid.spacing_z_m:.2f} m (must be 2.5-6.0 m).",
                hint="Adjust bay width/depth or plot size so bays fall between 2.5 and 6 m.",
            )
        )
    if plan.courses_per_floor < 4:
        issues.append(
            Issue(
                code="brick_courses",
                field="brick_height_mm",
                message=f"Only {plan.courses_per_floor} brick courses fit per floor.",
                hint="Use a smaller brick height or a taller floor.",
            )
        )
    usable = brief.floor_height_m - SLAB_THICKNESS_M
    remainder = usable - plan.courses_per_floor * plan.course_height_m
    if remainder > max(0.15, plan.course_height_m):
        issues.append(
            Issue(
                code="course_fit",
                severity="warn",
                field="brick_height_mm",
                message=f"Brick courses leave {remainder:.3f} m short of the slab soffit.",
                hint="Adjust brick height or mortar so courses fit the clear height.",
            )
        )
    if brief.brick_length_mm / 1000.0 > min(grid.spacing_x_m, grid.spacing_z_m):
        issues.append(
            Issue(
                code="brick_length",
                field="brick_length_mm",
                message="Brick length exceeds the shortest wall panel.",
            )
        )
    if brief.wall_thickness >= min(grid.spacing_x_m, grid.spacing_z_m) / 8:
        issues.append(
            Issue(
                code="wall_thickness",
                field="wall_thickness_m",
                message="Wall thickness is too large for the bay size.",
            )
        )
    for key, spec in brief.services.items():
        entry = SERVICE_BY_KEY.get(key)
        if not entry or not spec.enabled:
            continue
        if spec.type and spec.type not in {item["id"] for item in entry["types"]}:
            issues.append(
                Issue(
                    code="service_type",
                    field=f"services.{key}.type",
                    message=f"Unknown {entry['label'].lower()} type '{spec.type}'.",
                    hint="Pick one of the listed types.",
                )
            )
        if spec.unit not in entry["unit_options"]:
            issues.append(
                Issue(
                    code="service_unit",
                    field=f"services.{key}.unit",
                    message=f"{entry['label']} does not use the unit '{spec.unit}'.",
                    hint="Use one of: " + ", ".join(entry["unit_options"]) + ".",
                )
            )
    if not any(e.kind == "wall" for e in plan.elements):
        issues.append(Issue(code="no_walls", message="Plan has no wall elements."))
    if plan.duration_frames != round(brief.duration_seconds * plan.fps):
        issues.append(Issue(code="duration", field="duration_seconds", message="Timeline does not match the requested length."))
    return issues


def plan_preview_svg(plan: ConstructionPlan) -> str:
    """Simple front elevation with floors, columns and openings, plus the stage schedule."""
    w, _ = plan.footprint_m
    h = plan.total_height_m
    scale = 28.0
    pad = 40.0
    sched_w = 320.0
    elev_w = w * scale
    elev_h = h * scale
    width = elev_w + sched_w + pad * 3
    height = elev_h + pad * 2 + 24
    ox = pad
    oy = height - pad - 24
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.0f}" height="{height:.0f}" viewBox="0 0 {width:.0f} {height:.0f}">',
        f'<rect width="{width:.0f}" height="{height:.0f}" fill="#11151d"/>',
        f'<rect x="{ox:.1f}" y="{oy - elev_h:.1f}" width="{elev_w:.1f}" height="{elev_h:.1f}" fill="none" stroke="#f5f1e6" stroke-width="2"/>',
    ]
    floors = plan.brief.floors
    for f in range(1, floors):
        y = oy - f * plan.brief.floor_height_m * scale
        parts.append(f'<line x1="{ox:.1f}" y1="{y:.1f}" x2="{ox + elev_w:.1f}" y2="{y:.1f}" stroke="#7c8a99" stroke-width="1.5"/>')
    for i in range(plan.grid.columns_x):
        x = ox + (i * plan.grid.spacing_x_m) * scale
        parts.append(f'<rect x="{x - 4:.1f}" y="{oy - elev_h:.1f}" width="8" height="{elev_h:.1f}" fill="#5f6b7a"/>')
    for f in range(floors):
        base_y = oy - (f * plan.brief.floor_height_m + SLAB_THICKNESS_M) * scale
        for bay in range(plan.grid.bays_x):
            cx = ox + (bay + 0.5) * plan.grid.spacing_x_m * scale
            if f == 0 and bay == 0:
                bw = min(1.1, plan.grid.spacing_x_m - 0.5) * scale
                bh = DOOR_HEIGHT_M * scale
                parts.append(f'<rect x="{cx - bw / 2:.1f}" y="{base_y - bh:.1f}" width="{bw:.1f}" height="{bh:.1f}" fill="#2a3140" stroke="#f5f1e6"/>')
            else:
                bw = min(1.5, plan.grid.spacing_x_m * 0.5) * scale
                bh = WINDOW_HEIGHT_M * scale
                parts.append(
                    f'<rect x="{cx - bw / 2:.1f}" y="{base_y - (WINDOW_SILL_M + WINDOW_HEIGHT_M) * scale:.1f}" width="{bw:.1f}" height="{bh:.1f}" fill="#7fb3d5" stroke="#f5f1e6"/>'
                )
    tx = ox + elev_w + pad
    ty = pad + 18
    parts.append(f'<text x="{tx:.1f}" y="{ty:.1f}" fill="#f5f1e6" font-family="Arial, sans-serif" font-size="18" font-weight="700">{_esc(plan.title)}</text>')
    ty += 26
    for stage in plan.stages:
        parts.append(
            f'<text x="{tx:.1f}" y="{ty:.1f}" fill="#c7d0dc" font-family="Arial, sans-serif" font-size="13">'
            f'Day {stage.day_start}-{stage.day_end}  {_esc(stage.label)}</text>'
        )
        ty += 20
    parts.append("</svg>")
    return "\n".join(parts)


def _esc(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _plot_area(brief: BuildingBrief) -> float:
    if brief.plot_shape == "custom" and brief.plot_vertices_m:
        return _poly_area(brief.plot_vertices_m)
    return brief.plot_width_m * brief.plot_depth_m


def _poly_area(points: list[tuple[float, float]]) -> float:
    total = 0.0
    for index, (x1, y1) in enumerate(points):
        x2, y2 = points[(index + 1) % len(points)]
        total += x1 * y2 - x2 * y1
    return abs(total) / 2.0


def _point_in_poly(x: float, z: float, poly: list[tuple[float, float]]) -> bool:
    inside = False
    count = len(poly)
    for i in range(count):
        x1, z1 = poly[i]
        x2, z2 = poly[(i + 1) % count]
        if (z1 > z) != (z2 > z):
            cross = x1 + (z - z1) * (x2 - x1) / (z2 - z1)
            if x < cross:
                inside = not inside
    return inside


def _brick_estimate(brief: BuildingBrief, grid: Grid, courses: int) -> dict[str, Any]:
    brick_len = (brief.brick_length_mm + brief.mortar_mm) / 1000.0
    if brief.plot_shape == "custom" and brief.plot_vertices_m:
        pts = brief.plot_vertices_m
        perimeter = sum(
            math.hypot(pts[(i + 1) % len(pts)][0] - pts[i][0], pts[(i + 1) % len(pts)][1] - pts[i][1])
            for i in range(len(pts))
        )
    else:
        perimeter = 2.0 * (brief.plot_width_m + brief.plot_depth_m)
    per_course = max(1, int(round(perimeter / brick_len)))
    wall_height = courses * course_height_m(brief)
    wall_volume = perimeter * brief.wall_thickness * wall_height * brief.floors
    brick_volume = (
        brief.brick_length_mm / 1000.0 * brief.brick_width_mm / 1000.0 * brief.brick_height_mm / 1000.0
    ) or 1e-6
    return {
        "per_course": per_course,
        "per_floor": per_course * courses,
        "total_estimate": int(round(wall_volume / brick_volume)),
    }


def _service_summary(brief: BuildingBrief) -> dict[str, Any]:
    out: dict[str, Any] = {}
    palette = effective_materials(brief)
    for item in SERVICE_CATALOG:
        spec = brief.service(item["key"])
        if not spec.enabled:
            continue
        out[item["key"]] = {
            "label": item["label"],
            "type": spec.type or item["default_type"],
            "units": spec.units,
            "unit": spec.unit,
            "color": palette.get(item["material"], item["default_color"]),
            "stage": item["stage"],
        }
    return out


def _finalize_plan(
    title: str | None,
    brief: BuildingBrief,
    grid: Grid,
    stages: list[StageSpec],
    elements: list[BuildingElement],
    day: int,
    course_h: float,
    courses: int,
    top: float,
    w: float,
    d: float,
    th: float,
) -> ConstructionPlan:
    total_frames = round(brief.duration_seconds * FPS)
    weights = [max(1, stage.day_end - stage.day_start + 1) for stage in stages]
    weight_sum = sum(weights)
    raw = [max(1, int(total_frames * weight / weight_sum)) for weight in weights]
    diff = total_frames - sum(raw)
    i = 0
    while diff != 0:
        idx = i % len(raw)
        if diff > 0:
            raw[idx] += 1
            diff -= 1
        elif raw[idx] > 1:
            raw[idx] -= 1
            diff += 1
        i += 1
    cursor = 0
    for stage, length in zip(stages, raw):
        stage.frame_start = cursor
        stage.frame_end = cursor + length - 1
        cursor += length

    stage_map = {stage.id: stage for stage in stages}
    by_stage: dict[str, list[BuildingElement]] = {}
    for element in elements:
        by_stage.setdefault(element.stage, []).append(element)
    for stage_id, items in by_stage.items():
        stage = stage_map[stage_id]
        span = max(1, stage.frame_end - stage.frame_start + 1)
        days_span = max(0, stage.day_end - stage.day_start)
        for idx, element in enumerate(items):
            frac = 0.0 if len(items) == 1 else idx / float(len(items) - 1)
            element.appear_frame = stage.frame_start + min(span - 1, round(frac * (span - 1)))
            element.day = stage.day_start + round(frac * days_span)

    summary = {
        "elements": len(elements),
        "stages": len(stages),
        "by_kind": {kind: sum(1 for e in elements if e.kind == kind) for kind in sorted({e.kind for e in elements})},
        "total_days": day,
        "footprint_m": [round(w, 2), round(d, 2)],
        "total_height_m": round(top + 0.5, 2),
        "courses_per_floor": courses,
        "plot_shape": brief.plot_shape,
        "plot_area_m2": round(_plot_area(brief), 2),
        "wall_thickness_m": round(th, 3),
        "brick_mm": {
            "length": brief.brick_length_mm,
            "width": brief.brick_width_mm,
            "height": brief.brick_height_mm,
            "mortar": brief.mortar_mm,
        },
        "bricks_estimate": _brick_estimate(brief, grid, courses),
        "sun": solar.sun_for_brief(brief.facing, brief.sun_time, brief.latitude_deg),
        "unit_system": brief.unit_system,
        "services": _service_summary(brief),
    }
    return ConstructionPlan(
        title=title or f"{brief.floors}-storey house",
        brief=brief,
        grid=grid,
        stages=stages,
        elements=elements,
        fps=FPS,
        duration_frames=total_frames,
        total_days=day,
        course_height_m=round(course_h, 4),
        courses_per_floor=courses,
        footprint_m=(round(w, 2), round(d, 2)),
        total_height_m=round(top + 0.5, 2),
        summary=summary,
    )


def _cell_points(x0: float, z0: float, dx: float, dz: float) -> tuple[float, float]:
    return x0 + dx, z0 + dz


def _append_services(
    brief: BuildingBrief,
    grid: Grid,
    xs: list[float],
    zs: list[float],
    w: float,
    d: float,
    th: float,
    top: float,
    openings: list[dict[str, Any]],
    add: Callable[..., Any],
    stages: list[StageSpec],
    day: int,
) -> int:
    """Place enabled house services and fixtures after the roof stage."""
    enabled = [
        (item, brief.service(item["key"]))
        for item in SERVICE_CATALOG
        if brief.service(item["key"]).enabled
    ]
    if not enabled:
        return day
    floor_h = brief.floor_height_m
    slab = SLAB_THICKNESS_M
    usable = floor_h - slab
    door_ops = [op for op in openings if op["kind"] == "door"]
    window_ops = [op for op in openings if op["kind"] == "window"]
    cell_centres = [
        (xs[i] + grid.spacing_x_m / 2, zs[j] + grid.spacing_z_m / 2)
        for j in range(grid.bays_z)
        for i in range(grid.bays_x)
    ]
    stage_kinds: dict[str, set[str]] = {"mep": set(), "fixtures": set()}

    def place(stage: str, kind: str, pos: tuple[float, float, float], size: tuple[float, float, float], material: str, floor: int | None = None, rot: float = 0.0) -> None:
        add(kind, stage, pos, size, material, floor, rot)
        stage_kinds[stage].add(kind)

    def face_offset(op: dict[str, Any], out: float) -> tuple[float, float]:
        nx, nz = op["normal"]
        return op["cx"] + nx * (th / 2 + out), op["cz"] + nz * (th / 2 + out)

    def along(op: dict[str, Any], u: float, out: float) -> tuple[float, float]:
        fx, fz = face_offset(op, out)
        dx, dz = op["dir"]
        return fx + dx * u, fz + dz * u

    def opening_targets(ops: list[dict[str, Any]], spec: Any) -> list[dict[str, Any]]:
        count = int(spec.units) if spec.unit == "count" and spec.units > 0 else 0
        return ops[:count] if count > 0 else ops

    for item, spec in enabled:
        key = item["key"]
        material = item["material"]
        stage = item["stage"]
        service_type = spec.type or item["default_type"]
        if key == "door":
            for op in opening_targets(door_ops, spec):
                fx, fz = face_offset(op, -0.01)
                place(stage, "door", (fx, op["base"] + op["height"] / 2, fz), (op["width"], op["height"], 0.05), material, op["floor"], op["rot"])
        elif key == "window":
            for op in opening_targets(window_ops, spec):
                fx, fz = face_offset(op, 0.01)
                size = (op["width"], op["height"], 0.04)
                place(stage, "window", (fx, op["base"] + op["sill"] + op["height"] / 2, fz), size, material, op["floor"], op["rot"])
        elif key == "grill":
            for op in opening_targets(window_ops, spec):
                base_y = op["base"] + op["sill"]
                for u in (-op["width"] / 2 + 0.06, 0.0, op["width"] / 2 - 0.06):
                    fx, fz = along(op, u, 0.12)
                    place(stage, "grill", (fx, base_y + op["height"] / 2, fz), (0.03, op["height"] + 0.1, 0.03), material, op["floor"], op["rot"])
                for y in (base_y + 0.06, base_y + op["height"] - 0.06):
                    fx, fz = along(op, 0.0, 0.12)
                    place(stage, "grill", (fx, y, fz), (op["width"], 0.03, 0.03), material, op["floor"], op["rot"])
        elif key == "eave":
            for op in opening_targets(window_ops, spec):
                fx, fz = along(op, 0.0, 0.34)
                y = op["base"] + op["sill"] + op["height"] + 0.24
                place(stage, "eave", (fx, y, fz), (op["width"] + 0.5, 0.08, 0.62), material, op["floor"], op["rot"])
        elif key == "lighting":
            per_floor = int(spec.units) if spec.units > 0 else 2
            for floor in range(brief.floors):
                y = (floor + 1) * floor_h - slab - 0.06
                points = cell_centres[: max(1, per_floor)]
                for idx, (px, pz) in enumerate(points):
                    place(stage, "lighting", (px, y, pz), (0.22, 0.05, 0.22), material, floor)
                if service_type == "outdoor_flood":
                    place(stage, "lighting", (w / 2 - 0.4, 2.6, d / 2 + 0.15), (0.15, 0.1, 0.15), material, floor)
        elif key == "electrical":
            metres = spec.units if spec.unit == "metres" and spec.units > 0 else 0.0
            extra_runs = int(math.ceil(metres / max(w, 1.0))) if metres else 0
            for floor in range(brief.floors):
                base = floor * floor_h
                riser_x = -w / 2 + th + 0.08
                riser_z = d / 2 - th - 0.08
                place(stage, "electrical", (riser_x, base + slab + usable / 2, riser_z), (0.04, usable, 0.04), material, floor)
                place(stage, "electrical", (0, (floor + 1) * floor_h - slab - 0.05, riser_z), (max(0.4, w - 2 * th - 0.16), 0.04, 0.04), material, floor)
                n_points = int(spec.units) if spec.unit == "count" and spec.units > 0 else 2
                for p in range(max(1, n_points)):
                    frac = (p + 0.5) / max(1, n_points)
                    px = -w / 2 + th + 0.3 + frac * max(0.2, w - 2 * th - 0.6)
                    place(stage, "electrical", (px, base + 1.35, d / 2 - th - 0.025), (0.08, 0.12, 0.03), material, floor)
            for run in range(extra_runs):
                floor = run % brief.floors
                base = floor * floor_h
                px = -w / 2 + th + 0.25 + (run // brief.floors + 1) * max(0.6, (w - 2 * th - 0.5) / max(1, extra_runs + 1))
                px = min(w / 2 - th - 0.25, px)
                place(stage, "electrical", (px, base + slab + 0.2, 0), (0.04, 0.04, max(0.4, d - 2 * th - 0.16)), material, floor)
        elif key == "electric_unit":
            count = max(1, int(spec.units)) if spec.units > 0 else 1
            for idx in range(min(count, 8)):
                px = w / 2 - 0.75 - idx * 0.65
                place(stage, "electric_unit", (px, 1.6, d / 2 + 0.1), (0.45, 0.62, 0.18), material)
        elif key == "plumbing":
            metres = spec.units if spec.unit == "metres" and spec.units > 0 else 0.0
            extra_branches = int(math.ceil(metres / max(d, 1.0))) if metres else 0
            for floor in range(brief.floors):
                base = floor * floor_h
                pipe_x = w / 2 - th - 0.08
                pipe_z = -d / 2 + th + 0.08
                place(stage, "plumbing", (pipe_x, base + slab + usable / 2, pipe_z), (0.06, usable, 0.06), material, floor)
                place(stage, "plumbing", (pipe_x, base + slab + 0.15, 0), (0.06, 0.06, max(0.4, d - 2 * th - 0.16)), material, floor)
            for run in range(extra_branches):
                floor = run % brief.floors
                base = floor * floor_h
                pz = -d / 2 + th + 0.3 + (run // brief.floors + 1) * max(0.6, (d - 2 * th - 0.6) / max(1, extra_branches + 1))
                pz = min(d / 2 - th - 0.3, pz)
                place(stage, "plumbing", (0, base + slab + 0.2, pz), (max(0.4, w - 2 * th - 0.16), 0.06, 0.06), material, floor)
        elif key == "duct":
            count = int(spec.units) if spec.units > 0 else brief.floors
            side = 0.32 if service_type == "kitchen_exhaust" else 0.45
            for floor in range(min(brief.floors, max(1, count))):
                base = floor * floor_h
                place(stage, "duct", (w / 2 - th - side / 2 - 0.05, base + slab + usable / 2, -d / 2 + th + side / 2 + 0.05), (side, usable, side), material, floor)
        elif key == "drain":
            for floor in range(brief.floors):
                base = floor * floor_h
                place(stage, "drain", (-w / 2 + th + 0.2, base + slab + usable / 2, -d / 2 + th + 0.2), (0.09, usable, 0.09), material, floor)
            litres = spec.units if spec.unit == "litres" and spec.units > 0 else 2000.0
            side = max(0.9, min(2.4, (litres / 1000.0) ** (1.0 / 3.0)))
            if service_type == "soak_pit":
                size = (max(1.0, side), 0.9, max(1.0, side))
            elif service_type == "sewer_connection":
                size = (0.35, 0.35, max(1.2, d))
            else:
                size = (max(1.4, side * 1.35), max(0.65, side * 0.55), max(1.0, side))
            place(stage, "drain", (-w / 2 + size[0] / 2 + 0.3, size[1] / 2, -(d / 2 + 0.4 + size[2] / 2)), size, material)
        elif key == "water_storage":
            litres = spec.units if spec.unit == "litres" and spec.units > 0 else 1000.0
            side = max(0.8, min(2.2, (litres / 1000.0) ** (1.0 / 3.0)))
            if service_type == "underground_sump":
                size = (max(1.2, side * 1.4), 0.95, max(1.0, side))
            elif service_type == "rainwater_harvesting":
                size = (max(1.0, side), 0.85, max(1.0, side))
            else:
                size = (side, max(1.0, side * 0.9), side)
            place(stage, "water", (w / 2 + 0.4 + size[0] / 2, size[1] / 2 + 0.05, -d / 2 + size[2] / 2 + 0.4), size, material)
        elif key == "gas_pipeline":
            px = -w / 2 - 0.10
            place(stage, "gas_pipeline", (px, top / 2, d / 2 - 0.5), (0.05, top, 0.05), material)
            for floor in range(brief.floors):
                base = floor * floor_h
                place(stage, "gas_pipeline", (px, base + 1.0, 0), (0.05, 0.05, max(0.4, d - 1.0)), material, floor)
            if service_type == "cylinder_bank":
                count = max(1, int(spec.units)) if spec.units > 0 else 2
                for idx in range(min(count, 6)):
                    place(stage, "gas_pipeline", (px - 0.28, 0.45, d / 2 - 0.8 - idx * 0.42), (0.3, 0.9, 0.3), material)
        elif key == "overhead_tank":
            litres = spec.units if spec.unit == "litres" and spec.units > 0 else 1000.0
            side = max(0.8, min(2.4, (litres / 1000.0) ** (1.0 / 3.0) * 1.15))
            tx = w / 2 - side / 2 - 0.6
            tz = -d / 2 + side / 2 + 0.6
            place(stage, "overhead_tank", (tx, top + 0.125, tz), (side * 0.8, 0.25, side * 0.8), "concrete")
            place(stage, "overhead_tank", (tx, top + 0.25 + side * 0.4, tz), (side, side * 0.8, side), material)

    labels = {
        "mep": "Electrical, plumbing, gas, ducts and drainage",
        "fixtures": "Doors, windows, grills, eaves, lighting and tanks",
    }
    for stage_id in ("mep", "fixtures"):
        kinds = stage_kinds[stage_id]
        if not kinds:
            continue
        days = 4 if stage_id == "mep" else 3
        stages.append(
            StageSpec(
                id=stage_id,
                label=labels[stage_id],
                day_start=day + 1,
                day_end=day + days,
                kinds=sorted(kinds),
            )
        )
        day += days
    return day


def _custom_openings(
    brief: BuildingBrief, floor: int, edge: int, panel: int, panel_len: float
) -> list[tuple[float, float, float, float]]:
    if floor == 0 and edge == 0 and panel == 0:
        return [(0.0, min(1.1, max(0.7, panel_len - 0.4)), 0.0, DOOR_HEIGHT_M)]
    if panel_len < 1.8:
        return []
    want = (panel + edge) % 2 == 1 or (floor > 0 and edge == 0 and panel == 0) or (edge != 0 and panel == 1)
    if not want:
        return []
    ow = min(1.5, max(0.8, panel_len * 0.42))
    return [(0.0, ow, WINDOW_SILL_M, WINDOW_HEIGHT_M)]


def _build_custom_plan(brief: BuildingBrief, title: str | None = None) -> ConstructionPlan:
    """Build a plan for an irregular plot polygon given in (x, depth-from-front) metres."""
    raw = brief.plot_vertices_m or []
    xs_u = [p[0] for p in raw]
    ds_u = [p[1] for p in raw]
    ux0, ux1 = min(xs_u), max(xs_u)
    ud0, ud1 = min(ds_u), max(ds_u)
    w = ux1 - ux0
    d = ud1 - ud0
    cx0 = (ux0 + ux1) / 2
    cd0 = (ud0 + ud1) / 2
    poly = [(x - cx0, cd0 - dd) for x, dd in raw]
    centroid = (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly))

    grid = _grid(brief)
    xs = [-w / 2 + i * grid.spacing_x_m for i in range(grid.columns_x)]
    zs = [-d / 2 + j * grid.spacing_z_m for j in range(grid.columns_z)]
    sx, sz = grid.spacing_x_m, grid.spacing_z_m
    inside = [
        [
            _point_in_poly(xs[i] + sx / 2, zs[j] + sz / 2, poly)
            for i in range(grid.bays_x)
        ]
        for j in range(grid.bays_z)
    ]
    rows: list[list[tuple[int, int]]] = []
    for j in range(grid.bays_z):
        runs: list[tuple[int, int]] = []
        start: int | None = None
        for i in range(grid.bays_x):
            if inside[j][i] and start is None:
                start = i
            if not inside[j][i] and start is not None:
                runs.append((start, i - 1))
                start = None
        if start is not None:
            runs.append((start, grid.bays_x - 1))
        rows.append(runs)

    active: set[tuple[int, int]] = set()
    for j in range(grid.bays_z):
        for i in range(grid.bays_x):
            if inside[j][i]:
                active.update({(i, j), (i + 1, j), (i, j + 1), (i + 1, j + 1)})

    course_h = course_height_m(brief)
    brick_h = max(0.03, course_h - brief.mortar_mm / 1000.0)
    courses = courses_for_floor(brief)
    usable = brief.floor_height_m - SLAB_THICKNESS_M
    th = brief.wall_thickness
    elements: list[BuildingElement] = []
    stages: list[StageSpec] = []
    counter = {"n": 0}
    opening_records: list[dict[str, Any]] = []

    def add(
        kind: str,
        stage: str,
        pos: tuple[float, float, float],
        size: tuple[float, float, float],
        material: str,
        floor: int | None = None,
        rotation_y: float = 0.0,
    ) -> None:
        counter["n"] += 1
        elements.append(
            BuildingElement(
                id=f"e{counter['n']:04d}",
                kind=kind,
                stage=stage,
                position=(round(pos[0], 4), round(pos[1], 4), round(pos[2], 4)),
                size=(round(size[0], 4), round(size[1], 4), round(size[2], 4)),
                material=material,
                rotation_y=round(rotation_y, 2),
                floor=floor,
            )
        )

    def cell_edges(stage: str, y: float, height: float, width: float, kind: str, floor: int | None = None) -> None:
        for j in range(grid.bays_z + 1):
            for i in range(grid.bays_x):
                near_below = 0 <= j - 1 < grid.bays_z and inside[j - 1][i]
                near_above = 0 <= j < grid.bays_z and inside[j][i]
                if not (near_below or near_above):
                    continue
                add(kind, stage, (xs[i] + sx / 2, y, zs[j]), (max(0.2, sx - COLUMN_SIZE_M), height, width), "concrete", floor)
        for i in range(grid.bays_x + 1):
            for j in range(grid.bays_z):
                near_left = 0 <= i - 1 < grid.bays_x and inside[j][i - 1]
                near_right = 0 <= i < grid.bays_x and inside[j][i]
                if not (near_left or near_right):
                    continue
                add(kind, stage, (xs[i], y, zs[j] + sz / 2), (width, height, max(0.2, sz - COLUMN_SIZE_M)), "concrete", floor)

    # Excavation and foundation strips per row.
    for j, runs in enumerate(rows):
        for i0, i1 in runs:
            x0, x1 = xs[i0], xs[i1] + sx
            z0, z1 = zs[j], zs[j] + sz
            add("excavation", "site", ((x0 + x1) / 2, -0.25, (z0 + z1) / 2), (x1 - x0, 0.5, z1 - z0), "earth")
            add("pcc", "foundation", ((x0 + x1) / 2, -0.15, (z0 + z1) / 2), (x1 - x0 + 0.4, PCC_THICKNESS_M, z1 - z0 + 0.4), "pcc")
    stages.append(StageSpec(id="site", label="Excavation", day_start=1, day_end=2, kinds=["excavation"]))
    for i, j in sorted(active):
        add("footing", "foundation", (xs[i], -0.45, zs[j]), (FOOTING_SIZE_M, FOOTING_HEIGHT_M, FOOTING_SIZE_M), "concrete")
    cell_edges("foundation", 0.0, 0.30, 0.25, "plinth_beam")
    stages.append(
        StageSpec(
            id="foundation",
            label="PCC, footings and plinth beam",
            day_start=3,
            day_end=6,
            kinds=["pcc", "footing", "plinth_beam"],
        )
    )
    day = 6

    edges: list[dict[str, Any]] = []
    for index in range(len(poly)):
        p0 = poly[index]
        p1 = poly[(index + 1) % len(poly)]
        dx, dz = p1[0] - p0[0], p1[1] - p0[1]
        length = math.hypot(dx, dz)
        if length < 0.2:
            continue
        dirx, dirz = dx / length, dz / length
        nx, nz = dirz, -dirx
        mx, mz = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2
        if (mx - centroid[0]) * nx + (mz - centroid[1]) * nz < 0:
            nx, nz = -nx, -nz
        n_panels = max(1, int(round(length / 4.0)))
        edges.append(
            {
                "p0": p0,
                "dir": (dirx, dirz),
                "normal": (nx, nz),
                "length": length,
                "panels": n_panels,
                "panel_len": length / n_panels,
                "rot": math.degrees(math.atan2(-dirz, dirx)),
            }
        )

    for floor in range(brief.floors):
        base = floor * brief.floor_height_m
        slab_y = base + brief.floor_height_m - SLAB_THICKNESS_M
        structure_id = f"floor{floor + 1}_structure"
        walls_id = f"floor{floor + 1}_walls"
        finish_id = f"floor{floor + 1}_finish"
        for i, j in sorted(active):
            add(
                "column",
                structure_id,
                (xs[i], base + (brief.floor_height_m - SLAB_THICKNESS_M) / 2, zs[j]),
                (COLUMN_SIZE_M, brief.floor_height_m - SLAB_THICKNESS_M, COLUMN_SIZE_M),
                "steel" if brief.structure == "steel_frame" else "concrete",
                floor,
            )
        cell_edges(structure_id, slab_y, BEAM_DEPTH_M, BEAM_WIDTH_M, "beam", floor)
        for j, runs in enumerate(rows):
            for i0, i1 in runs:
                x0, x1 = xs[i0] - 0.15, xs[i1] + sx + 0.15
                z0, z1 = zs[j] - 0.15, zs[j] + sz + 0.15
                add("slab", structure_id, ((x0 + x1) / 2, slab_y + SLAB_THICKNESS_M / 2, (z0 + z1) / 2), (x1 - x0, SLAB_THICKNESS_M, z1 - z0), "concrete", floor)
        stages.append(
            StageSpec(
                id=structure_id,
                label=f"Floor {floor + 1}: columns, beams and slab",
                day_start=day + 1,
                day_end=day + 5,
                kinds=["column", "beam", "slab"],
                floor=floor,
            )
        )
        day += 5

        wall_bottom = base + SLAB_THICKNESS_M
        for edge_index, edge in enumerate(edges):
            p0 = edge["p0"]
            dirx, dirz = edge["dir"]
            nx, nz = edge["normal"]
            rot = edge["rot"]
            panel_len = edge["panel_len"]
            for k in range(edge["panels"]):
                u0 = k * panel_len
                u_mid = u0 + panel_len / 2
                cx = p0[0] + dirx * u_mid
                cz = p0[1] + dirz * u_mid
                ops = _custom_openings(brief, floor, edge_index, k, panel_len)
                for centre, ow, sill, oh in ops:
                    opening_records.append(
                        {
                            "floor": floor,
                            "kind": "door" if sill == 0 else "window",
                            "cx": cx + dirx * centre,
                            "cz": cz + dirz * centre,
                            "dir": (dirx, dirz),
                            "normal": (nx, nz),
                            "width": ow,
                            "sill": sill,
                            "height": oh,
                            "base": wall_bottom,
                            "rot": rot,
                        }
                    )
                for c in range(courses):
                    y0 = wall_bottom + c * course_h
                    for u0, u1 in _solid_spans(panel_len, ops, y0, y0 + course_h, wall_bottom):
                        mid = (u0 + u1) / 2.0
                        width = u1 - u0
                        add("wall", walls_id, (cx + dirx * mid, y0 + brick_h / 2, cz + dirz * mid), (width, brick_h, th), "brick", floor, rot)
                for centre, ow, sill, oh in ops:
                    oy = wall_bottom + sill + oh + 0.10
                    add("lintel", walls_id, (cx + dirx * centre, oy, cz + dirz * centre), (ow + 0.3, 0.2, th + 0.04), "concrete", floor, rot)
        stages.append(
            StageSpec(
                id=walls_id,
                label=f"Floor {floor + 1}: brick walls",
                day_start=day + 1,
                day_end=day + 8,
                kinds=["wall", "lintel"],
                floor=floor,
            )
        )
        day += 8

        if brief.finish != "plain":
            material = {"plaster": "plaster", "paint": "paint", "tile": "tile"}[brief.finish]
            for edge_index, edge in enumerate(edges):
                p0 = edge["p0"]
                dirx, dirz = edge["dir"]
                nx, nz = edge["normal"]
                rot = edge["rot"]
                panel_len = edge["panel_len"]
                for k in range(edge["panels"]):
                    u_mid = (k + 0.5) * panel_len
                    cx = p0[0] + dirx * u_mid + nx * (th / 2 + 0.02)
                    cz = p0[1] + dirz * u_mid + nz * (th / 2 + 0.02)
                    ops = _custom_openings(brief, floor, edge_index, k, panel_len)
                    breaks = _vertical_breaks(ops, usable)
                    for ya, yb in zip(breaks, breaks[1:]):
                        for u0, u1 in _solid_spans(panel_len, ops, wall_bottom + ya, wall_bottom + yb, wall_bottom):
                            mid = (u0 + u1) / 2.0
                            width = u1 - u0
                            add(
                                "finish",
                                finish_id,
                                (cx + dirx * mid, wall_bottom + (ya + yb) / 2, cz + dirz * mid),
                                (width, yb - ya, 0.04),
                                material,
                                floor,
                                rot,
                            )
        for j, runs in enumerate(rows):
            for i0, i1 in runs:
                x0, x1 = xs[i0] + 0.1, xs[i1] + sx - 0.1
                z0, z1 = zs[j] + 0.1, zs[j] + sz - 0.1
                add("floor_finish", finish_id, ((x0 + x1) / 2, base + SLAB_THICKNESS_M + 0.02, (z0 + z1) / 2), (max(0.1, x1 - x0), 0.04, max(0.1, z1 - z0)), "tile", floor)
        stages.append(
            StageSpec(
                id=finish_id,
                label=f"Floor {floor + 1}: plaster and floor finish",
                day_start=day + 1,
                day_end=day + 4,
                kinds=["finish", "floor_finish"],
                floor=floor,
            )
        )
        day += 4

    top = brief.floors * brief.floor_height_m
    for edge in edges:
        p0 = edge["p0"]
        dirx, dirz = edge["dir"]
        panel_len = edge["panel_len"]
        for k in range(edge["panels"]):
            u_mid = (k + 0.5) * panel_len
            cx = p0[0] + dirx * u_mid
            cz = p0[1] + dirz * u_mid
            add("parapet", "roof", (cx, top + 0.25, cz), (panel_len, 0.5, th), "brick", None, edge["rot"])
    stages.append(StageSpec(id="roof", label="Roof parapet", day_start=day + 1, day_end=day + 3, kinds=["parapet"]))
    day += 3

    day = _append_services(brief, grid, xs, zs, w, d, th, top, opening_records, add, stages, day)
    return _finalize_plan(title, brief, grid, stages, elements, day, course_h, courses, top, w, d, th)

