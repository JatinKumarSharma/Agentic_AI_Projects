"""3D Character Studio: part-by-part character building, rigging, animation and rendering.

A separate subsystem from the vector-animation production pipeline.
"""

from .animation import PRESET_NAMES, AnimationClip, Keyframe, Track, make_preset, sample_pose
from .camera import Camera, VIEWS, frame_character
from .character import (
    CharacterBuilder,
    CharacterDef,
    Part,
    assemble_rest_mesh,
    build_character,
    validate_character,
)
from .gltf import export_gltf
from .material import Material
from .math3d import Vec3
from .mesh import AssembledMesh, Mesh
from .pose import Pose, builtin_poses
from .renderer import PROFILES, render_animation, render_still
from .service import Studio3DService, default_service
from .skeleton import Bone, Skeleton
from .skinning import SkinnedMesh, skin_mesh
from .store import ProjectStore

__all__ = [
    "AnimationClip", "AssembledMesh", "Bone", "Camera", "CharacterBuilder", "CharacterDef",
    "Keyframe", "Material", "Mesh", "Part", "Pose", "PRESET_NAMES", "PROFILES", "ProjectStore",
    "Skeleton", "SkinnedMesh", "Studio3DService", "Track", "VIEWS", "Vec3",
    "assemble_rest_mesh", "build_character", "builtin_poses", "default_service", "export_gltf",
    "frame_character", "make_preset", "render_animation", "render_still", "sample_pose",
    "skin_mesh", "validate_character",
]
