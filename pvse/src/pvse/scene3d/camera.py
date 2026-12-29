"""Camera, camera track and orbit helper for multi-object scenes."""

from __future__ import annotations

from dataclasses import dataclass, field
from math import cos, radians, sin
from typing import Any, Sequence

from pvse.studio3d.camera import Camera
from pvse.studio3d.math3d import Vec3, v_lerp

__all__ = ["Camera", "CameraTrack", "orbit_camera"]


def orbit_camera(target: Vec3, radius: float, angle_deg: float, height: float, fov_deg: float = 40.0) -> Camera:
    a = radians(angle_deg)
    position: Vec3 = (target[0] + radius * sin(a), target[1] + height, target[2] + radius * cos(a))
    return Camera(position=position, target=target, fov_deg=fov_deg)


@dataclass
class CameraTrack:
    """Piecewise linear camera track; keyframes are (frame, Camera)."""

    keyframes: list[tuple[int, Camera]] = field(default_factory=list)

    def add(self, frame: int, camera: Camera) -> None:
        self.keyframes.append((int(frame), camera))
        self.keyframes.sort(key=lambda item: item[0])

    def sample(self, frame: int) -> Camera:
        if not self.keyframes:
            return Camera()
        if frame <= self.keyframes[0][0]:
            return self.keyframes[0][1]
        if frame >= self.keyframes[-1][0]:
            return self.keyframes[-1][1]
        for (f0, c0), (f1, c1) in zip(self.keyframes, self.keyframes[1:]):
            if f0 <= frame <= f1:
                t = 0.0 if f1 == f0 else (frame - f0) / float(f1 - f0)
                return Camera(
                    position=v_lerp(c0.position, c1.position, t),
                    target=v_lerp(c0.target, c1.target, t),
                    fov_deg=c0.fov_deg + (c1.fov_deg - c0.fov_deg) * t,
                )
        return self.keyframes[-1][1]

    def frames(self) -> list[int]:
        return [frame for frame, _ in self.keyframes]

    @staticmethod
    def from_specs(specs: Sequence[tuple[int, dict[str, Any]]]) -> "CameraTrack":
        track = CameraTrack()
        for frame, spec in specs:
            track.add(
                frame,
                Camera(
                    position=tuple(spec["position"]),
                    target=tuple(spec["target"]),
                    fov_deg=float(spec.get("fov_deg", 40.0)),
                ),
            )
        return track
