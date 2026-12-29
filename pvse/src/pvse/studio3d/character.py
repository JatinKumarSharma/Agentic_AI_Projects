"""Character definition: parts assembled on a skeleton, with a default humanoid template."""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Tuple

from .math3d import Vec3, compose
from .material import Material
from .mesh import AssembledMesh
from .pose import Pose, builtin_poses
from .primitives import build_primitive
from .skeleton import Bone, Skeleton


@dataclass
class Part:
    id: str
    primitive: str
    bone: str
    size: Dict[str, float] = field(default_factory=dict)
    position: Vec3 = (0.0, 0.0, 0.0)
    rotation: Vec3 = (0.0, 0.0, 0.0)
    material: str = "skin"
    blend: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "primitive": self.primitive,
            "bone": self.bone,
            "size": {k: float(v) for k, v in self.size.items()},
            "position": [float(self.position[0]), float(self.position[1]), float(self.position[2])],
            "rotation": [float(self.rotation[0]), float(self.rotation[1]), float(self.rotation[2])],
            "material": self.material,
            "blend": float(self.blend),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Part":
        pos = data.get("position") or [0.0, 0.0, 0.0]
        rot = data.get("rotation") or [0.0, 0.0, 0.0]
        return cls(
            id=data["id"],
            primitive=data.get("primitive", "ellipsoid"),
            bone=data["bone"],
            size={k: float(v) for k, v in (data.get("size") or {}).items()},
            position=(float(pos[0]), float(pos[1]), float(pos[2])),
            rotation=(float(rot[0]), float(rot[1]), float(rot[2])),
            material=data.get("material", "skin"),
            blend=float(data.get("blend", 0.0)),
        )


@dataclass
class CharacterDef:
    id: str
    name: str
    height: float
    parts: List[Part]
    skeleton: Skeleton
    materials: Dict[str, Material] = field(default_factory=dict)
    poses: Dict[str, Pose] = field(default_factory=dict)
    units: str = "meters"

    def part(self, part_id: str) -> Part:
        for p in self.parts:
            if p.id == part_id:
                return p
        raise KeyError(f"No part named {part_id}")

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "units": self.units,
            "height": float(self.height),
            "parts": [p.to_dict() for p in self.parts],
            "skeleton": self.skeleton.to_list(),
            "materials": {name: m.to_dict() for name, m in self.materials.items()},
            "poses": {name: pose.to_dict() for name, pose in self.poses.items()},
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CharacterDef":
        materials = {
            name: Material.from_dict(name, mdata)
            for name, mdata in (data.get("materials") or {}).items()
        }
        if not materials:
            materials = default_materials()
        poses = {
            name: Pose.from_dict(name, pdata)
            for name, pdata in (data.get("poses") or {}).items()
        }
        return cls(
            id=data["id"],
            name=data.get("name", data["id"]),
            height=float(data.get("height", 1.8)),
            parts=[Part.from_dict(p) for p in (data.get("parts") or [])],
            skeleton=Skeleton.from_list(data.get("skeleton") or []),
            materials=materials,
            poses=poses,
            units=data.get("units", "meters"),
        )


def default_materials() -> Dict[str, Material]:
    return {
        "skin": Material("skin", "#e0ac69"),
        "shirt": Material("shirt", "#3b6ea5"),
        "pants": Material("pants", "#2d3a4a"),
        "shoe": Material("shoe", "#1e1e24"),
        "hair": Material("hair", "#2b1d14"),
        "eye": Material("eye", "#1b1b1f"),
    }


_HUMAN_BASE_HEIGHT = 1.8


def _default_human_bones(s: float) -> List[Bone]:
    def p(x: float, y: float, z: float = 0.0) -> Vec3:
        return (x * s, y * s, z * s)

    return [
        Bone("root", None, p(0, 0.0), p(0, 0.1)),
        Bone("pelvis", "root", p(0, 0.95), p(0, 1.05)),
        Bone("spine", "pelvis", p(0, 1.05), p(0, 1.30)),
        Bone("chest", "spine", p(0, 1.30), p(0, 1.50)),
        Bone("neck", "chest", p(0, 1.50), p(0, 1.60)),
        Bone("head", "neck", p(0, 1.60), p(0, 1.80)),
        Bone("l_upper_arm", "chest", p(0.20, 1.44), p(0.28, 1.15)),
        Bone("l_forearm", "l_upper_arm", p(0.28, 1.15), p(0.32, 0.88)),
        Bone("l_hand", "l_forearm", p(0.32, 0.88), p(0.34, 0.76)),
        Bone("r_upper_arm", "chest", p(-0.20, 1.44), p(-0.28, 1.15)),
        Bone("r_forearm", "r_upper_arm", p(-0.28, 1.15), p(-0.32, 0.88)),
        Bone("r_hand", "r_forearm", p(-0.32, 0.88), p(-0.34, 0.76)),
        Bone("l_thigh", "pelvis", p(0.10, 0.95), p(0.11, 0.52)),
        Bone("l_shin", "l_thigh", p(0.11, 0.52), p(0.11, 0.10)),
        Bone("l_foot", "l_shin", p(0.11, 0.10), p(0.11, 0.02, 0.16)),
        Bone("r_thigh", "pelvis", p(-0.10, 0.95), p(-0.11, 0.52)),
        Bone("r_shin", "r_thigh", p(-0.11, 0.52), p(-0.11, 0.10)),
        Bone("r_foot", "r_shin", p(-0.11, 0.10), p(-0.11, 0.02, 0.16)),
    ]


def _default_human_parts(s: float) -> List[Part]:
    def p(x: float, y: float, z: float = 0.0) -> Vec3:
        return (x * s, y * s, z * s)

    def sz(**kw: float) -> Dict[str, float]:
        return {k: v * s for k, v in kw.items()}

    return [
        Part("pelvis", "capsule", "pelvis", sz(radius=0.15, length=0.12), p(0, 0.98, 0), material="pants"),
        Part("torso", "capsule", "spine", sz(radius=0.17, length=0.28), p(0, 1.22, 0), material="shirt"),
        Part("chest", "ellipsoid", "chest", sz(rx=0.20, ry=0.13, rz=0.12), p(0, 1.42, 0), material="shirt"),
        Part("neck", "cylinder", "neck", sz(radius=0.055, height=0.12), p(0, 1.55, 0), material="skin"),
        Part("head", "ellipsoid", "head", sz(rx=0.105, ry=0.13, rz=0.115), p(0, 1.68, 0), material="skin"),
        Part("hair", "ellipsoid", "head", sz(rx=0.11, ry=0.075, rz=0.12), p(0, 1.755, -0.01), material="hair"),
        Part("nose", "cone", "head", sz(radius=0.015, height=0.05), p(0, 1.66, 0.11),
             rotation=(90.0, 0.0, 0.0), material="skin"),
        Part("eye_l", "sphere", "head", sz(radius=0.02), p(0.04, 1.70, 0.10), material="eye"),
        Part("eye_r", "sphere", "head", sz(radius=0.02), p(-0.04, 1.70, 0.10), material="eye"),
        Part("l_upper_arm", "capsule", "l_upper_arm", sz(radius=0.05, length=0.22), p(0.24, 1.295, 0),
             rotation=(0.0, 0.0, 15.4), material="shirt", blend=0.3),
        Part("r_upper_arm", "capsule", "r_upper_arm", sz(radius=0.05, length=0.22), p(-0.24, 1.295, 0),
             rotation=(0.0, 0.0, -15.4), material="shirt", blend=0.3),
        Part("l_forearm", "capsule", "l_forearm", sz(radius=0.04, length=0.20), p(0.30, 1.015, 0),
             rotation=(0.0, 0.0, 8.4), material="skin"),
        Part("r_forearm", "capsule", "r_forearm", sz(radius=0.04, length=0.20), p(-0.30, 1.015, 0),
             rotation=(0.0, 0.0, -8.4), material="skin"),
        Part("l_hand", "ellipsoid", "l_hand", sz(rx=0.045, ry=0.065, rz=0.03), p(0.33, 0.82, 0),
             rotation=(0.0, 0.0, 9.5), material="skin"),
        Part("r_hand", "ellipsoid", "r_hand", sz(rx=0.045, ry=0.065, rz=0.03), p(-0.33, 0.82, 0),
             rotation=(0.0, 0.0, -9.5), material="skin"),
        Part("l_thigh", "capsule", "l_thigh", sz(radius=0.075, length=0.28), p(0.105, 0.735, 0),
             material="pants", blend=0.2),
        Part("r_thigh", "capsule", "r_thigh", sz(radius=0.075, length=0.28), p(-0.105, 0.735, 0),
             material="pants", blend=0.2),
        Part("l_shin", "capsule", "l_shin", sz(radius=0.055, length=0.30), p(0.11, 0.31, 0), material="pants"),
        Part("r_shin", "capsule", "r_shin", sz(radius=0.055, length=0.30), p(-0.11, 0.31, 0), material="pants"),
        Part("l_foot", "box", "l_foot", sz(sx=0.09, sy=0.07, sz=0.22), p(0.11, 0.04, 0.05), material="shoe"),
        Part("r_foot", "box", "r_foot", sz(sx=0.09, sy=0.07, sz=0.22), p(-0.11, 0.04, 0.05), material="shoe"),
    ]


def _swap_side(name: str) -> str:
    if name.startswith("l_"):
        return "r_" + name[2:]
    if name.startswith("r_"):
        return "l_" + name[2:]
    return name


def validate_character(defn: CharacterDef) -> List[str]:
    """Return a list of human-readable problems; empty means valid."""
    errors: List[str] = []
    if not defn.parts:
        errors.append("Character has no parts")
    if defn.height <= 0:
        errors.append("Character height must be positive")
    seen = set()
    for part in defn.parts:
        if part.id in seen:
            errors.append(f"Duplicate part id: {part.id}")
        seen.add(part.id)
        if part.bone not in defn.skeleton.by_name:
            errors.append(f"Part {part.id} uses unknown bone {part.bone}")
        if part.material not in defn.materials:
            errors.append(f"Part {part.id} uses unknown material {part.material}")
        if not part.size:
            errors.append(f"Part {part.id} has no size")
        for key, value in part.size.items():
            if value <= 0:
                errors.append(f"Part {part.id} size {key} must be positive")
        if part.primitive.lower() not in ("ellipsoid", "sphere", "capsule", "cylinder", "cone", "box"):
            errors.append(f"Part {part.id} has unknown primitive {part.primitive}")
        if not (0.0 <= part.blend <= 1.0):
            errors.append(f"Part {part.id} blend must be between 0 and 1")
    try:
        Skeleton(defn.skeleton.bones)
    except ValueError as exc:
        errors.append(str(exc))
    return errors


class CharacterBuilder:
    """Fluent builder for a CharacterDef (part by part)."""

    def __init__(self, name: str = "character", height: float = 1.8):
        self.defn = CharacterDef(
            id=name.lower().replace(" ", "_"),
            name=name,
            height=float(height),
            parts=[],
            skeleton=Skeleton([Bone("root", None, (0.0, 0.0, 0.0), (0.0, 0.1, 0.0))]),
            materials=default_materials(),
            poses=builtin_poses(),
        )

    @classmethod
    def from_humanoid(cls, name: str = "character", height: float = 1.8) -> "CharacterBuilder":
        builder = cls(name=name, height=height)
        scale = float(height) / _HUMAN_BASE_HEIGHT
        builder.defn.skeleton = Skeleton(_default_human_bones(scale))
        builder.defn.parts = _default_human_parts(scale)
        return builder

    def set_skeleton(self, bones: List[Bone]) -> "CharacterBuilder":
        self.defn.skeleton = Skeleton(bones)
        return self

    def add_part(self, part: Part) -> "CharacterBuilder":
        if any(p.id == part.id for p in self.defn.parts):
            raise ValueError(f"Part {part.id} already exists")
        self.defn.parts.append(part)
        return self

    def remove_part(self, part_id: str) -> "CharacterBuilder":
        before = len(self.defn.parts)
        self.defn.parts = [p for p in self.defn.parts if p.id != part_id]
        if len(self.defn.parts) == before:
            raise KeyError(f"No part named {part_id}")
        return self

    def set_part(self, part_id: str, **changes: Any) -> "CharacterBuilder":
        part = self.defn.part(part_id)
        for key, value in changes.items():
            if not hasattr(part, key):
                raise ValueError(f"Part has no field {key}")
            setattr(part, key, value)
        return self

    def attach(self, part_id: str, bone: str) -> "CharacterBuilder":
        self.defn.part(part_id).bone = bone
        return self

    def mirror_part(self, part_id: str, suffix: str | None = None) -> "CharacterBuilder":
        src = self.defn.part(part_id)
        new_id = src.id.replace("_l", "_r") if "_l" in src.id else src.id + (suffix or "_r")
        if any(p.id == new_id for p in self.defn.parts):
            raise ValueError(f"Part {new_id} already exists")
        mirrored = Part(
            id=new_id,
            primitive=src.primitive,
            bone=_swap_side(src.bone),
            size=dict(src.size),
            position=(-src.position[0], src.position[1], src.position[2]),
            rotation=(src.rotation[0], -src.rotation[1], -src.rotation[2]),
            material=src.material,
            blend=src.blend,
        )
        self.defn.parts.append(mirrored)
        return self

    def build(self) -> CharacterDef:
        errors = validate_character(self.defn)
        if errors:
            raise ValueError("Invalid character: " + "; ".join(errors))
        return self.defn


def assemble_rest_mesh(defn: CharacterDef, seg: int = 16) -> AssembledMesh:
    """Merge all parts (transformed to their rest positions) into one indexed mesh."""
    vertices: List[Vec3] = []
    faces: List[Tuple[int, ...]] = []
    face_materials: List[str] = []
    vertex_bone: List[str] = []
    vertex_blend: List[float] = []
    vertex_parent_bone: List[str] = []
    bones = defn.skeleton.by_name
    for part in defn.parts:
        mesh = build_primitive(part.primitive, part.size, seg=seg, material=part.material)
        mesh = mesh.transform(compose(part.position, part.rotation))
        offset = len(vertices)
        vertices.extend(mesh.vertices)
        faces.extend(tuple(i + offset for i in f) for f in mesh.faces)
        face_materials.extend([part.material] * len(mesh.faces))
        vertex_bone.extend([part.bone] * len(mesh.vertices))
        vertex_blend.extend([part.blend] * len(mesh.vertices))
        parent = bones[part.bone].parent if part.bone in bones else None
        vertex_parent_bone.extend([parent or ""] * len(mesh.vertices))
    return AssembledMesh(
        vertices=vertices,
        faces=faces,
        face_materials=face_materials,
        vertex_bone=vertex_bone,
        vertex_blend=vertex_blend,
        vertex_parent_bone=vertex_parent_bone,
    )


def build_character(name: str, template: str = "human", height: float = 1.8) -> CharacterDef:
    """Create a character from a named template."""
    if template in ("human", "humanoid"):
        return CharacterBuilder.from_humanoid(name=name, height=height).build()
    raise ValueError(f"Unknown character template: {template}")
