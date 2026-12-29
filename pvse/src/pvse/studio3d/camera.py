"""Basic pinhole camera for the 3D character studio."""

from dataclasses import dataclass
from typing import Any, Dict, Tuple

from .math3d import Mat4, Vec3, look_at, perspective


@dataclass
class Camera:
    position: Vec3 = (0.0, 1.0, 4.0)
    target: Vec3 = (0.0, 0.9, 0.0)
    fov_deg: float = 40.0
    up: Vec3 = (0.0, 1.0, 0.0)
    near: float = 0.05
    far: float = 200.0

    def view_matrix(self) -> Mat4:
        return look_at(self.position, self.target, self.up)

    def projection_matrix(self, aspect: float) -> Mat4:
        return perspective(self.fov_deg, aspect, self.near, self.far)

    def to_dict(self) -> dict[str, Any]:
        return {
            "position": list(self.position),
            "target": list(self.target),
            "fov_deg": self.fov_deg,
        }


VIEWS: Tuple[str, ...] = ("front", "three_quarter", "side", "back")


def frame_character(view: str, height: float = 1.8) -> Camera:
    """Camera preset framed around a standing character of the given height."""
    h = float(height)
    aim = (0.0, h * 0.52, 0.0)
    dist = h * 2.2
    if view == "front":
        pos: Vec3 = (0.0, aim[1], dist)
    elif view == "three_quarter":
        pos = (dist * 0.58, aim[1] + h * 0.15, dist * 0.82)
    elif view == "side":
        pos = (dist, aim[1], 0.0)
    elif view == "back":
        pos = (0.0, aim[1], -dist)
    else:
        raise ValueError(f"Unknown camera view: {view}")
    return Camera(position=pos, target=aim, fov_deg=40.0)


def camera_from_spec(spec: Dict[str, Any], height: float = 1.8) -> Camera:
    """Accept either a preset name ('front') or {position, target, fov_deg}."""
    if isinstance(spec, Camera):
        return spec
    if not spec:
        return frame_character("three_quarter", height)
    if isinstance(spec, str):
        return frame_character(spec, height)
    return Camera(
        position=tuple(spec.get("position", (0.0, 1.0, 4.0))),
        target=tuple(spec.get("target", (0.0, height * 0.52, 0.0))),
        fov_deg=float(spec.get("fov_deg", 40.0)),
    )
