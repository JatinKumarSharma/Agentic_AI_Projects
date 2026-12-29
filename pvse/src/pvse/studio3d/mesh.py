"""Triangle/quad mesh container and transforms."""

from dataclasses import dataclass, field
from typing import List, Sequence, Tuple

from .math3d import Mat4, Vec3, transform_dir, transform_point, v_cross, v_len, v_norm, v_sub

Face = Tuple[int, ...]


@dataclass
class Mesh:
    vertices: List[Vec3] = field(default_factory=list)
    faces: List[Face] = field(default_factory=list)
    material: str = "default"

    def transform(self, m: Mat4) -> "Mesh":
        return Mesh(
            vertices=[transform_point(m, v) for v in self.vertices],
            faces=list(self.faces),
            material=self.material,
        )

    def transform_rigid(self, m: Mat4) -> "Mesh":
        """Transform a mesh that has no perspective component (same as transform)."""
        return self.transform(m)

    def merge(self, other: "Mesh") -> "Mesh":
        offset = len(self.vertices)
        return Mesh(
            vertices=list(self.vertices) + list(other.vertices),
            faces=list(self.faces) + [tuple(i + offset for i in f) for f in other.faces],
            material=self.material,
        )

    def bounds(self) -> Tuple[Vec3, Vec3]:
        if not self.vertices:
            return ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0))
        xs = [v[0] for v in self.vertices]
        ys = [v[1] for v in self.vertices]
        zs = [v[2] for v in self.vertices]
        return ((min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs)))

    def center(self) -> Vec3:
        lo, hi = self.bounds()
        return ((lo[0] + hi[0]) / 2.0, (lo[1] + hi[1]) / 2.0, (lo[2] + hi[2]) / 2.0)

    def triangles(self) -> List[Tuple[int, int, int]]:
        tris: List[Tuple[int, int, int]] = []
        for face in self.faces:
            for i in range(1, len(face) - 1):
                tris.append((face[0], face[i], face[i + 1]))
        return tris

    def face_normal(self, face: Sequence[int]) -> Vec3:
        a = self.vertices[face[0]]
        for i in range(1, len(face) - 1):
            n = v_cross(v_sub(self.vertices[face[i]], a), v_sub(self.vertices[face[i + 1]], a))
            if v_len(n) > 1e-12:
                return v_norm(n)
        return (0.0, 1.0, 0.0)

    def vertex_normals(self) -> List[Vec3]:
        acc = [[0.0, 0.0, 0.0] for _ in self.vertices]
        for tri in self.triangles():
            normal = self.face_normal(tri)
            for idx in tri:
                acc[idx][0] += normal[0]
                acc[idx][1] += normal[1]
                acc[idx][2] += normal[2]
        return [v_norm((n[0], n[1], n[2])) for n in acc]

    def triangle_count(self) -> int:
        return sum(max(0, len(f) - 2) for f in self.faces)

    def is_outward_wound(self) -> bool:
        """True when most face normals point away from the mesh centre."""
        centre = self.center()
        positive = 0
        total = 0
        for tri in self.triangles():
            a = self.vertices[tri[0]]
            normal = self.face_normal(tri)
            to_face = v_sub(a, centre)
            if v_len(to_face) < 1e-12:
                continue
            total += 1
            if normal[0] * to_face[0] + normal[1] * to_face[1] + normal[2] * to_face[2] > 0:
                positive += 1
        return total > 0 and positive >= total * 0.9

    def flipped(self) -> "Mesh":
        return Mesh(
            vertices=list(self.vertices),
            faces=[tuple(reversed(f)) for f in self.faces],
            material=self.material,
        )

    def ensure_outward(self) -> "Mesh":
        return self if self.is_outward_wound() else self.flipped()


@dataclass
class AssembledMesh:
    """A character character's whole rest mesh, tagged with bone ownership per vertex."""

    vertices: List[Vec3]
    faces: List[Face]
    face_materials: List[str]
    vertex_bone: List[str]
    vertex_blend: List[float]
    vertex_parent_bone: List[str]
    material: str = "default"

    def as_mesh(self) -> Mesh:
        return Mesh(vertices=self.vertices, faces=self.faces, material=self.material)

    def bounds(self) -> Tuple[Vec3, Vec3]:
        return self.as_mesh().bounds()
