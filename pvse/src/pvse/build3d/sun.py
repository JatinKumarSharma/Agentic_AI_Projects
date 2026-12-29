"""Solar position and light direction for Building Studio.

The house front faces `facing`; the scene +z axis is the front and +x is the
right side seen from the front. Sun azimuth is compass degrees clockwise from
north, computed with the standard declination / hour-angle formulas.
"""

from __future__ import annotations

import math
from typing import Any

from pvse.build3d.models import FACING_DEGREES, Facing, SunTime

SUN_HOURS: dict[str, float] = {
    "morning": 9.0,
    "noon": 12.5,
    "afternoon": 15.0,
    "evening": 17.5,
}
SUN_DAY_OF_YEAR = 80  # spring equinox: declination ~ 0, neutral all-year reference
COMPASS_NAMES = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]


def compass_label(azimuth_deg: float) -> str:
    index = int((azimuth_deg % 360) / 22.5 + 0.5) % 16
    return COMPASS_NAMES[index]


def solar_position(latitude_deg: float, hour: float, day_of_year: int = SUN_DAY_OF_YEAR) -> tuple[float, float]:
    """Return (azimuth_deg clockwise from north, elevation_deg) of the sun."""
    lat = math.radians(latitude_deg)
    decl = math.radians(23.45 * math.sin(math.radians(360.0 * (284 + day_of_year) / 365.0)))
    hour_angle = math.radians(15.0 * (hour - 12.0))
    sin_elev = math.sin(lat) * math.sin(decl) + math.cos(lat) * math.cos(decl) * math.cos(hour_angle)
    elevation = math.asin(max(-1.0, min(1.0, sin_elev)))
    cos_elev = max(1e-6, math.cos(elevation))
    az = math.degrees(
        math.atan2(
            math.sin(hour_angle),
            math.cos(hour_angle) * math.sin(lat) - math.tan(decl) * math.cos(lat),
        )
    )
    azimuth = (180.0 + az) % 360.0
    return azimuth, math.degrees(elevation)


def sun_for_brief(facing: Facing, sun_time: SunTime, latitude_deg: float) -> dict[str, Any]:
    facing_deg = FACING_DEGREES[facing]
    hour = SUN_HOURS[sun_time]
    azimuth, elevation = solar_position(latitude_deg, hour)
    rel = math.radians(azimuth - facing_deg)
    cos_elev = math.cos(math.radians(elevation))
    # Direction toward the sun in scene axes: +z front, +x right, +y up.
    light = (math.sin(rel) * cos_elev, max(0.12, math.sin(math.radians(elevation))), math.cos(rel) * cos_elev)
    norm = math.sqrt(sum(v * v for v in light)) or 1.0
    light = (round(light[0] / norm, 4), round(light[1] / norm, 4), round(light[2] / norm, 4))

    sun_x = math.sin(rel)
    sun_z = math.cos(rel)
    lit: list[str] = []
    if sun_z > 0.2:
        lit.append("front")
    if sun_x > 0.2:
        lit.append("right")
    if -sun_x > 0.2:
        lit.append("left")
    if -sun_z > 0.2:
        lit.append("back")
    if not lit:
        lit = ["roof"]
    shadow_compass = compass_label(azimuth + 180.0)
    side_text = "roof and " if lit == ["roof"] else ""
    lit_text = " + ".join(lit)
    elevation_text = f"{elevation:.0f}°"
    summary = (
        f"{sun_time.capitalize()} sun from {compass_label(azimuth)} ({azimuth:.0f}°), {elevation_text} high: "
        f"{side_text}{lit_text} facade{'s' if len(lit) > 1 else ''} lit; shadows fall toward {shadow_compass}."
    )
    return {
        "facing": facing,
        "facing_deg": facing_deg,
        "sun_time": sun_time,
        "hour": hour,
        "latitude_deg": latitude_deg,
        "azimuth_deg": round(azimuth, 1),
        "azimuth_compass": compass_label(azimuth),
        "elevation_deg": round(elevation, 1),
        "light_dir": list(light),
        "lit_facades": lit,
        "shadow_direction": shadow_compass,
        "summary": summary,
    }
