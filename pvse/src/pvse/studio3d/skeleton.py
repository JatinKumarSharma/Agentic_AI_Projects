"""Skeleton definition and forward kinematics for 3D characters."""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from .math3d import (
    IDENTITY, Mat4, Vec3, mat_mul, rotate_euler, translate, v_len,
)


@dataclass
class Bone:
    name: str
    parent: Optional[str]
    head: Vec3
    tail: Vec3

    @property
    def length(self) -> float:
        return v_len((self.tail[0] - self.head[0], self.tail[1] - self.head[1],
                      self.tail[2] - self.head[2]))

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "parent": self.parent,
            "head": [float(self.head[0]), float(self.head[1]), float(self.head[2])],
            "tail": [float(self.tail[0]), float(self.tail[1]), float(self.tail[2])],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Bone":
        head = data["head"]
        tail = data["tail"]
        return cls(
            name=data["name"],
            parent=data.get("parent"),
            head=(float(head[0]), float(head[1]), float(head[2])),
            tail=(float(tail[0]), float(tail[1]), float(tail[2])),
        )


class Skeleton:
    """Ordered collection of bones forming a tree with a single root."""

    def __init__(self, bones: List[Bone]):
        self.bones: List[Bone] = list(bones)
        self.by_name: Dict[str, Bone] = {}
        for bone in self.bones:
            if bone.name in self.by_name:
                raise ValueError(f"Duplicate bone name: {bone.name}")
            self.by_name[bone.name] = bone
        for bone in self.bones:
            if bone.parent is not None and bone.parent not in self.by_name:
                raise ValueError(f"Bone {bone.name} has unknown parent {bone.parent}")
        roots = [b for b in self.bones if b.parent is None]
        if len(roots) != 1:
            raise ValueError(f"Skeleton must have exactly one root, found {len(roots)}")
        self.root = roots[0].name
        self._order = self._topological_order()

    def _topological_order(self) -> List[str]:
        children: Dict[str, List[str]] = {b.name: [] for b in self.bones}
        for bone in self.bones:
            if bone.parent is not None:
                children[bone.parent].append(bone.name)
        order: List[str] = []
        stack = [self.root]
        seen = set()
        while stack:
            name = stack.pop()
            if name in seen:
                raise ValueError(f"Skeleton contains a cycle at {name}")
            seen.add(name)
            order.append(name)
            stack.extend(reversed(children[name]))
        if len(order) != len(self.bones):
            raise ValueError("Skeleton contains disconnected bones")
        return order

    def order(self) -> List[str]:
        return list(self._order)

    def children_of(self, name: str) -> List[str]:
        return [b.name for b in self.bones if b.parent == name]

    def rest_world(self) -> Dict[str, Mat4]:
        """Rest-pose world matrix per bone (rest frames have identity rotation)."""
        return {b.name: translate(b.head[0], b.head[1], b.head[2]) for b in self.bones}

    def world_transforms(
        self,
        rotations: Optional[Dict[str, Vec3]] = None,
        root_offset: Vec3 = (0.0, 0.0, 0.0),
    ) -> Dict[str, Mat4]:
        """Forward kinematics: world matrix per bone for the given local Euler rotations."""
        rotations = rotations or {}
        world: Dict[str, Mat4] = {}
        for name in self._order:
            bone = self.by_name[name]
            rot = rotate_euler(*rotations.get(name, (0.0, 0.0, 0.0)))
            if bone.parent is None:
                base = translate(
                    bone.head[0] + root_offset[0],
                    bone.head[1] + root_offset[1],
                    bone.head[2] + root_offset[2],
                )
                world[name] = mat_mul(base, rot) if any(rotations.get(name, (0, 0, 0))) else base
            else:
                parent = self.by_name[bone.parent]
                local_head = (
                    bone.head[0] - parent.head[0],
                    bone.head[1] - parent.head[1],
                    bone.head[2] - parent.head[2],
                )
                parent_world = world[bone.parent]
                moved = mat_mul(parent_world, translate(*local_head))
                world[name] = mat_mul(moved, rot) if any(rotations.get(name, (0, 0, 0))) else moved
        return world

    def to_list(self) -> List[dict[str, Any]]:
        return [b.to_dict() for b in self.bones]

    @classmethod
    def from_list(cls, items: List[dict[str, Any]]) -> "Skeleton":
        return cls([Bone.from_dict(item) for item in items])
