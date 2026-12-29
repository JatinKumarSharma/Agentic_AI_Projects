"""Deform an assembled rest mesh by a skeleton pose."""

from dataclasses import dataclass
from typing import Dict, List, Tuple

from .math3d import Mat4, Vec3, inverse, mat_mul, transform_point, v_lerp
from .mesh import AssembledMesh, Face
from .pose import Pose
from .skeleton import Skeleton


@dataclass
class SkinnedMesh:
    vertices: List[Vec3]
    faces: List[Face]
    face_materials: List[str]

    def vertex_count(self) -> int:
        return len(self.vertices)


def bone_deltas(skeleton: Skeleton, pose: Pose) -> Dict[str, Mat4]:
    """Per-bone transform mapping rest-space points to posed space."""
    world = skeleton.world_transforms(pose.bones, pose.root_offset)
    rest_inv = {name: inverse(m) for name, m in skeleton.rest_world().items()}
    return {name: mat_mul(world[name], rest_inv[name]) for name in world}


def skin_mesh(assembled: AssembledMesh, skeleton: Skeleton, pose: Pose) -> SkinnedMesh:
    deltas = bone_deltas(skeleton, pose)
    identity = (1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0)
    vertices: List[Vec3] = []
    for i, v in enumerate(assembled.vertices):
        bone = assembled.vertex_bone[i]
        blend = assembled.vertex_blend[i]
        m_bone = deltas.get(bone, identity)
        posed = transform_point(m_bone, v)
        if blend > 0.0:
            parent_bone = assembled.vertex_parent_bone[i]
            m_parent = deltas.get(parent_bone, identity)
            if m_parent is not identity:
                parent_posed = transform_point(m_parent, v)
                posed = v_lerp(posed, parent_posed, blend)
        vertices.append(posed)
    return SkinnedMesh(
        vertices=vertices,
        faces=list(assembled.faces),
        face_materials=list(assembled.face_materials),
    )
