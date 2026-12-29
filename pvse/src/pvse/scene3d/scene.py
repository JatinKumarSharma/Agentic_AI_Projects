"""Scene graph: named mesh nodes with visibility windows, plus 2D overlays."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from pvse.studio3d.material import Material
from pvse.studio3d.math3d import Mat4, compose
from pvse.studio3d.mesh import Mesh

from .rig import CharacterRig  # noqa: F401  (re-exported for scene builders and job loading)


@dataclass
class SceneNode:
    name: str
    mesh: Mesh
    position: tuple[float, float, float] = (0.0, 0.0, 0.0)
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0)
    scale: tuple[float, float, float] = (1.0, 1.0, 1.0)
    material: str = "default"
    visible_from: int = 0
    visible_until: Optional[int] = None
    appear_frame: Optional[int] = None
    stage: Optional[str] = None
    face_materials: Optional[list[str]] = None
    rig: Optional[CharacterRig] = None
    opacity_keyframes: Optional[list[tuple[int, float]]] = None

    def matrix(self) -> Mat4:
        return compose(self.position, self.rotation, self.scale)

    def is_visible(self, frame: int) -> bool:
        if frame < self.visible_from:
            return False
        if self.visible_until is not None and frame > self.visible_until:
            return False
        return True


def sample_opacity(keyframes: Optional[list[tuple[int, float]]], frame: int) -> float:
    """Linearly interpolate (frame, opacity) keyframes; 1.0 when there are none."""
    if not keyframes:
        return 1.0
    points = sorted((int(f), max(0.0, min(1.0, float(v)))) for f, v in keyframes)
    if frame <= points[0][0]:
        return points[0][1]
    if frame >= points[-1][0]:
        return points[-1][1]
    for (f0, v0), (f1, v1) in zip(points, points[1:]):
        if f0 <= frame <= f1:
            if f1 == f0:
                return v1
            return v0 + (v1 - v0) * (frame - f0) / (f1 - f0)
    return 1.0


def _opacity_variant(materials: dict[str, Any], name: str, factor: float) -> str:
    base = materials[name]
    key = f"{name}@{factor:.4f}"
    if key not in materials:
        materials[key] = Material(
            name=key,
            color=base.color,
            roughness=base.roughness,
            metallic=base.metallic,
            opacity=max(0.0, min(1.0, base.opacity * factor)),
        )
    return key


@dataclass
class Overlay:
    text: str
    frame_from: int
    frame_until: int
    x: int = 24
    y: int = 28
    scale: int = 3
    color: tuple[int, int, int] = (245, 241, 230)
    subtext: str = ""
    sub_y: Optional[int] = None
    sub_scale: int = 2

    def active(self, frame: int) -> bool:
        return self.frame_from <= frame <= self.frame_until


@dataclass
class Ground:
    y: float = 0.0
    half_extent: float = 120.0
    cells: int = 20
    color: str = "#6d7b66"
    shadows: bool = True
    shadow_color: str = "#3d473c"


@dataclass
class Scene:
    nodes: list[SceneNode] = field(default_factory=list)
    materials: dict[str, Material] = field(default_factory=dict)
    overlays: list[Overlay] = field(default_factory=list)
    background: tuple[int, int, int] = (18, 20, 28)
    ground: Optional[Ground] = None
    light_dir: tuple[float, float, float] = (-0.4, 0.8, 0.7)

    def add(self, node: SceneNode) -> SceneNode:
        self.nodes.append(node)
        return node

    def ensure_material(self, name: str, color: str, opacity: float = 1.0) -> Material:
        material = self.materials.get(name)
        if material is None:
            material = Material(name=name, color=color, opacity=opacity)
            self.materials[name] = material
        return material

    def geometry(self, frame: int) -> tuple[list[Any], list[Any], list[Any], dict[str, Any]]:
        """Flatten visible nodes into vertex/face/material lists for the rasterizer."""
        vertices, faces, face_materials, materials, _ = self.geometry_with_groups(frame)
        return vertices, faces, face_materials, materials

    def geometry_with_groups(self, frame: int) -> tuple[list[Any], list[Any], list[Any], dict[str, Any], list[tuple[int, int]]]:
        """Like geometry(), also returning each node's (start, end) vertex range."""
        vertices: list[Any] = []
        faces: list[Any] = []
        face_materials: list[str] = []
        groups: list[tuple[int, int]] = []
        materials = dict(self.materials)
        if "default" not in materials:
            materials["default"] = Material(name="default", color="#cccccc")
        for node in self.nodes:
            if not node.is_visible(frame):
                continue
            per_face = node.face_materials
            if node.rig is not None:
                skinned = node.rig.sample(frame)
                mesh = Mesh(vertices=list(skinned.vertices), faces=list(skinned.faces))
                per_face = skinned.face_materials
            else:
                mesh = node.mesh
            mesh = mesh.transform(node.matrix())
            offset = len(vertices)
            vertices.extend(mesh.vertices)
            groups.append((offset, len(vertices)))
            material = node.material or mesh.material or "default"
            if material not in materials:
                materials[material] = Material(name=material, color="#cccccc")
            factor = sample_opacity(node.opacity_keyframes, frame)
            for index, face in enumerate(mesh.faces):
                faces.append(tuple(i + offset for i in face))
                face_material = (
                    per_face[index]
                    if per_face is not None and index < len(per_face) and per_face[index]
                    else material
                )
                if face_material not in materials:
                    materials[face_material] = Material(name=face_material, color="#cccccc")
                if factor < 0.999:
                    face_material = _opacity_variant(materials, face_material, factor)
                face_materials.append(face_material)
        return vertices, faces, face_materials, materials, groups
