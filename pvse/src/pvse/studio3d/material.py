"""Surface materials for the 3D character studio."""

from dataclasses import dataclass
from typing import Any, Tuple


def hex_to_rgb(color: str) -> Tuple[float, float, float]:
    """Convert a CSS hex colour (#rgb, #rgba, #rrggbb or #rrggbbaa) to floats in 0..1."""
    text = color.strip().lstrip("#")
    if len(text) in (3, 4):
        text = "".join(ch * 2 for ch in text)
    if len(text) in (6, 8):
        text = text[:6]
    else:
        raise ValueError(f"Invalid color: {color!r}")
    return (
        int(text[0:2], 16) / 255.0,
        int(text[2:4], 16) / 255.0,
        int(text[4:6], 16) / 255.0,
    )


@dataclass
class Material:
    name: str = "default"
    color: str = "#cccccc"
    roughness: float = 0.85
    metallic: float = 0.0
    opacity: float = 1.0

    def rgb(self) -> Tuple[float, float, float]:
        return hex_to_rgb(self.color)

    def to_dict(self) -> dict[str, Any]:
        return {
            "color": self.color,
            "roughness": self.roughness,
            "metallic": self.metallic,
            "opacity": self.opacity,
        }

    @classmethod
    def from_dict(cls, name: str, data: dict[str, Any]) -> "Material":
        return cls(
            name=name,
            color=data.get("color", "#cccccc"),
            roughness=float(data.get("roughness", 0.85)),
            metallic=float(data.get("metallic", 0.0)),
            opacity=float(data.get("opacity", 1.0)),
        )
