"""Animated character rig for scene3d: walks a ping-pong path with a procedural walk cycle."""

from __future__ import annotations

import math
from typing import Any, List, Optional, Tuple

from pvse.studio3d.character import CharacterDef, assemble_rest_mesh
from pvse.studio3d.math3d import compose, transform_point
from pvse.studio3d.pose import Pose
from pvse.studio3d.skinning import SkinnedMesh, skin_mesh


class CharacterRig:
    """A character that walks back and forth along a 2D path, posed per frame."""

    def __init__(
        self,
        character: dict[str, Any],
        path: List[Tuple[float, float]],
        fps: int = 24,
        speed: float = 0.6,
        phase: float = 0.0,
        stride: float = 0.8,
        yaw_offset: float = 0.0,
        seg: int = 8,
    ):
        self.character = character
        self.path = [(float(p[0]), float(p[1])) for p in (path or [(0.0, 0.0)])]
        self.fps = max(1, int(fps))
        self.speed = float(speed)
        self.phase = float(phase)
        self.stride = max(0.1, float(stride))
        self.yaw_offset = float(yaw_offset)
        self.seg = max(4, int(seg))
        self._defn = CharacterDef.from_dict(character)
        self._assembled = assemble_rest_mesh(self._defn, seg=self.seg)
        self._lengths: List[float] = []
        total = 0.0
        for a, b in zip(self.path, self.path[1:]):
            length = math.hypot(b[0] - a[0], b[1] - a[1])
            self._lengths.append(length)
            total += length
        self._total = total

    def to_dict(self) -> dict[str, Any]:
        return {
            "character": self.character,
            "path": [list(p) for p in self.path],
            "fps": self.fps,
            "speed": self.speed,
            "phase": self.phase,
            "stride": self.stride,
            "yaw_offset": self.yaw_offset,
            "seg": self.seg,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CharacterRig":
        return cls(
            character=data["character"],
            path=data.get("path") or [(0.0, 0.0)],
            fps=int(data.get("fps", 24)),
            speed=float(data.get("speed", 0.6)),
            phase=float(data.get("phase", 0.0)),
            stride=float(data.get("stride", 0.8)),
            yaw_offset=float(data.get("yaw_offset", 0.0)),
            seg=int(data.get("seg", 8)),
        )

    def _point_at(self, distance: float) -> Tuple[Tuple[float, float], Tuple[float, float]]:
        if self._total <= 1e-9:
            return self.path[0], (0.0, 1.0)
        remaining = distance
        for a, b in zip(self.path, self.path[1:]):
            dx, dz = b[0] - a[0], b[1] - a[1]
            length = math.hypot(dx, dz)
            if length <= 1e-9:
                continue
            if remaining <= length:
                u = max(0.0, min(1.0, remaining / length))
                return (a[0] + dx * u, a[1] + dz * u), (dx / length, dz / length)
            remaining -= length
        a, b = self.path[-2], self.path[-1]
        dx, dz = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dz) or 1.0
        return b, (dx / length, dz / length)

    def pose_at(self, travel: float) -> Pose:
        cycle = 2.0 * math.pi * travel / self.stride
        step = math.sin(cycle)
        pose = Pose("walk")
        pose.set("l_thigh", -30.0 * step, 0.0, 0.0)
        pose.set("r_thigh", 30.0 * step, 0.0, 0.0)
        pose.set("l_shin", 34.0 * max(0.0, -step), 0.0, 0.0)
        pose.set("r_shin", 34.0 * max(0.0, step), 0.0, 0.0)
        pose.set("l_upper_arm", 22.0 * step, 0.0, 0.0)
        pose.set("r_upper_arm", -22.0 * step, 0.0, 0.0)
        pose.set("l_forearm", -14.0 - 8.0 * step, 0.0, 0.0)
        pose.set("r_forearm", -14.0 + 8.0 * step, 0.0, 0.0)
        pose.set("spine", 4.0, 0.0, 0.0)
        pose.with_root(0.0, 0.025 * abs(math.sin(cycle)), 0.0)
        return pose

    def world_pose(self, frame: int) -> Optional[Tuple[Tuple[float, float], float, float]]:
        """(x, z), facing yaw in degrees and distance walked at the given frame."""
        time_s = float(frame) / self.fps + self.phase
        travel = max(0.0, self.speed * time_s)
        if self._total <= 1e-9:
            pos = self.path[0]
            dx, dz = 0.0, 1.0
        else:
            lap = travel % (2.0 * self._total)
            reverse = lap > self._total
            dist = 2.0 * self._total - lap if reverse else lap
            pos, (dx, dz) = self._point_at(dist)
            if reverse:
                dx, dz = -dx, -dz
        yaw = math.degrees(math.atan2(dx, dz)) + self.yaw_offset
        return pos, yaw, travel

    def sample(self, frame: int) -> SkinnedMesh:
        placed = self.world_pose(frame)
        assert placed is not None
        pos, yaw, travel = placed
        skinned = skin_mesh(self._assembled, self._defn.skeleton, self.pose_at(travel))
        matrix = compose((pos[0], 0.0, pos[1]), (0.0, yaw, 0.0))
        return SkinnedMesh(
            vertices=[transform_point(matrix, v) for v in skinned.vertices],
            faces=skinned.faces,
            face_materials=skinned.face_materials,
        )
