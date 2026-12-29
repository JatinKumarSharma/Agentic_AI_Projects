"""Building Studio models (ADR 0006, ADR 0008): spec, plan, stages, elements."""

from __future__ import annotations

import math
import re
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

StructurePreset = Literal["rcc_frame", "load_bearing", "steel_frame"]
FinishName = Literal["plaster", "paint", "tile", "plain"]
Palette = Literal["daylight", "dusk", "blueprint"]
Resolution = Literal[
    "preview", "hd", "fullhd", "480p", "720p", "1080p", "1440p", "2160p", "custom"
]
Facing = Literal["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
SunTime = Literal["morning", "noon", "afternoon", "evening"]
PlotShape = Literal["rectangle", "custom"]
UnitSystem = Literal["metric", "imperial"]
ServiceUnit = Literal["count", "metres", "litres"]
HEX_COLOR = r"^#[0-9a-fA-F]{6}$"
RESOLUTIONS = {
    "preview": (640, 360),
    "hd": (1280, 720),
    "fullhd": (1920, 1080),
    "480p": (854, 480),
    "720p": (1280, 720),
    "1080p": (1920, 1080),
    "1440p": (2560, 1440),
    "2160p": (3840, 2160),
}
FACING_DEGREES: dict[str, float] = {
    "N": 0.0,
    "NE": 45.0,
    "E": 90.0,
    "SE": 135.0,
    "S": 180.0,
    "SW": 225.0,
    "W": 270.0,
    "NW": 315.0,
}


class ServiceSpec(BaseModel):
    """A house service or fixture the user can specify by type, units and colour."""

    enabled: bool = False
    type: str | None = None
    units: float = Field(default=0.0, ge=0.0, le=10000.0)
    unit: ServiceUnit = "count"
    color: str | None = Field(default=None, pattern=HEX_COLOR)


def _polygon_area(points: list[tuple[float, float]]) -> float:
    total = 0.0
    for index, (x1, z1) in enumerate(points):
        x2, z2 = points[(index + 1) % len(points)]
        total += x1 * z2 - x2 * z1
    return abs(total) / 2.0


def _segments_intersect(
    a: tuple[float, float],
    b: tuple[float, float],
    c: tuple[float, float],
    d: tuple[float, float],
) -> bool:
    def orient(p: tuple[float, float], q: tuple[float, float], r: tuple[float, float]) -> float:
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    o1, o2, o3, o4 = orient(a, b, c), orient(a, b, d), orient(c, d, a), orient(c, d, b)
    if (o1 > 1e-9 and o2 < -1e-9 or o1 < -1e-9 and o2 > 1e-9) and (
        o3 > 1e-9 and o4 < -1e-9 or o3 < -1e-9 and o4 > 1e-9
    ):
        return True
    return False


def validate_plot_vertices(vertices: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Validate a plot boundary in metres: (x across, d from front) from front-left (0, 0)."""
    if len(vertices) < 3 or len(vertices) > 16:
        raise ValueError("Custom plot needs between 3 and 16 corner points")
    cleaned: list[tuple[float, float]] = []
    for point in vertices:
        x, d = float(point[0]), float(point[1])
        if not (math.isfinite(x) and math.isfinite(d)):
            raise ValueError("Plot corner coordinates must be numbers")
        if any(abs(x - cx) < 0.05 and abs(d - cd) < 0.05 for cx, cd in cleaned):
            raise ValueError("Plot corners must not repeat")
        cleaned.append((x, d))
    xs = [p[0] for p in cleaned]
    ds = [p[1] for p in cleaned]
    width = max(xs) - min(xs)
    depth = max(ds) - min(ds)
    if width < 6.0 or depth < 6.0:
        raise ValueError(f"Plot span must be at least 6 m each way (got {width:.1f} x {depth:.1f} m)")
    if width > 60.0 or depth > 60.0:
        raise ValueError(f"Plot span must be at most 60 m each way (got {width:.1f} x {depth:.1f} m)")
    if _polygon_area(cleaned) < 20.0:
        raise ValueError("Plot area must be at least 20 m²")
    count = len(cleaned)
    for i in range(count):
        a, b = cleaned[i], cleaned[(i + 1) % count]
        for j in range(i + 2, count):
            if i == 0 and j == count - 1:
                continue
            p3, p4 = cleaned[j], cleaned[(j + 1) % count]
            if _segments_intersect(a, b, p3, p4):
                raise ValueError("Plot outline crosses itself; list corners in order around the plot")
    return cleaned


class BuildingBrief(BaseModel):
    plot_width_m: float = Field(default=12.0, ge=6.0, le=60.0)
    plot_depth_m: float = Field(default=10.0, ge=6.0, le=60.0)
    plot_shape: PlotShape = "rectangle"
    plot_vertices_m: list[tuple[float, float]] | None = None
    floors: int = Field(default=5, ge=1, le=12)
    floor_height_m: float = Field(default=3.2, ge=2.4, le=5.0)
    bay_width_m: float = Field(default=4.0, ge=2.0, le=8.0)
    bay_depth_m: float = Field(default=4.0, ge=2.0, le=8.0)
    structure: StructurePreset = "rcc_frame"
    brick_length_mm: int = Field(default=230, ge=120, le=400)
    brick_width_mm: int = Field(default=115, ge=50, le=300)
    brick_height_mm: int = Field(default=75, ge=40, le=150)
    wall_thickness_m: float | None = Field(default=None, ge=0.10, le=0.45)
    mortar_mm: int = Field(default=10, ge=5, le=25)
    finish: FinishName = "plaster"
    palette: Palette = "daylight"
    facing: Facing = "N"
    sun_time: SunTime = "morning"
    latitude_deg: float = Field(default=23.5, ge=-60.0, le=60.0)
    unit_system: UnitSystem = "metric"
    colors: dict[str, str] = Field(default_factory=dict)
    services: dict[str, ServiceSpec] = Field(default_factory=dict)
    duration_seconds: float = Field(default=24.0, ge=10.0, le=120.0)
    workers: int = Field(default=4, ge=0, le=12)
    xray: bool = False
    ghost: bool = False
    resolution: Resolution = "preview"
    width: int | None = Field(default=None, ge=240, le=4320)
    height: int | None = Field(default=None, ge=240, le=4320)
    platform: str = "all"
    accept_platform_advice: bool = False
    answers: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _check_resolution(self) -> "BuildingBrief":
        if self.resolution == "custom":
            if self.width is None or self.height is None:
                raise ValueError("Custom resolution needs both width and height")
            if self.width % 2 or self.height % 2:
                raise ValueError("Custom resolution width and height must be even numbers")
        return self

    @property
    def facing_deg(self) -> float:
        return FACING_DEGREES[self.facing]

    @property
    def wall_thickness(self) -> float:
        """Wall thickness in metres: explicit value, else one brick length (230 mm default)."""
        return self.wall_thickness_m if self.wall_thickness_m is not None else self.brick_length_mm / 1000.0

    @field_validator("colors")
    @classmethod
    def _check_colors(cls, value: dict[str, str]) -> dict[str, str]:
        cleaned: dict[str, str] = {}
        for key, color in value.items():
            name = str(key).strip()
            if not name:
                raise ValueError("Colour material name must not be empty")
            text = str(color).strip()
            if not text.startswith("#"):
                text = "#" + text
            if not re.fullmatch(HEX_COLOR, text):
                raise ValueError(f"Colour for '{name}' must be a hex code like #b5523b")
            cleaned[name] = text.lower()
        return cleaned

    @model_validator(mode="after")
    def _check_geometry(self) -> "BuildingBrief":
        if self.brick_width_mm >= self.brick_length_mm:
            raise ValueError("Brick width must be smaller than brick length")
        if self.plot_shape == "custom":
            if not self.plot_vertices_m:
                raise ValueError("Custom plot shape needs plot_vertices_m corner points")
            cleaned = validate_plot_vertices(self.plot_vertices_m)
            self.plot_vertices_m = [(round(x, 3), round(d, 3)) for x, d in cleaned]
            xs = [p[0] for p in cleaned]
            ds = [p[1] for p in cleaned]
            self.plot_width_m = round(max(xs) - min(xs), 3)
            self.plot_depth_m = round(max(ds) - min(ds), 3)
        else:
            self.plot_vertices_m = None
        return self

    def service(self, key: str) -> ServiceSpec:
        return self.services.get(key) or ServiceSpec()


class Grid(BaseModel):
    bays_x: int
    bays_z: int
    spacing_x_m: float
    spacing_z_m: float
    columns_x: int
    columns_z: int


class StageSpec(BaseModel):
    id: str
    label: str
    day_start: int
    day_end: int
    kinds: list[str]
    floor: int | None = None
    frame_start: int = 0
    frame_end: int = 0


class BuildingElement(BaseModel):
    id: str
    kind: str
    stage: str
    position: tuple[float, float, float]
    size: tuple[float, float, float]
    material: str
    rotation_y: float = 0.0
    floor: int | None = None
    day: int = 1
    appear_frame: int = 0


class ConstructionPlan(BaseModel):
    title: str
    brief: BuildingBrief
    grid: Grid
    stages: list[StageSpec]
    elements: list[BuildingElement]
    fps: int = 24
    duration_frames: int
    total_days: int
    course_height_m: float
    courses_per_floor: int
    footprint_m: tuple[float, float]
    total_height_m: float
    summary: dict[str, Any] = Field(default_factory=dict)
