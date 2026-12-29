"""Construction workers for Building Studio scenes, built from studio3d humanoids."""

from __future__ import annotations

from typing import Any, List, Optional, Tuple

from pvse.scene3d.rig import CharacterRig
from pvse.scene3d.scene import Scene, SceneNode
from pvse.studio3d.character import CharacterBuilder, Part
from pvse.studio3d.material import Material
from pvse.studio3d.mesh import Mesh

from .models import ConstructionPlan

WORKER_MATERIALS = {
    "skin": "#c98d5a",
    "shirt": "#f08a24",
    "pants": "#3a4a5c",
    "shoe": "#1e1e24",
    "helmet": "#f4c430",
    "eye": "#1b1b1f",
}
_DROP_PARTS = ("hair", "nose", "eye_l", "eye_r")
_MAX_WORKERS = 12


def worker_character(height: float = 1.68) -> dict[str, Any]:
    """A hi-vis site worker: the stock humanoid with a hard hat and fewer parts for fast renders."""
    defn = CharacterBuilder.from_humanoid(name="worker", height=height).build()
    scale = height / 1.8
    defn.parts = [p for p in defn.parts if p.id not in _DROP_PARTS]
    defn.materials = {name: Material(name=name, color=color) for name, color in WORKER_MATERIALS.items()}
    defn.poses = {}
    defn.parts.append(
        Part("helmet", "ellipsoid", "head", {"rx": 0.125 * scale, "ry": 0.09 * scale, "rz": 0.14 * scale},
             (0.0, 1.79 * scale, 0.0), material="helmet")
    )
    defn.parts.append(
        Part("helmet_brim", "ellipsoid", "head", {"rx": 0.16 * scale, "ry": 0.022 * scale, "rz": 0.19 * scale},
             (0.0, 1.745 * scale, 0.05 * scale), material="helmet")
    )
    return defn.to_dict()


def worker_paths(plot_width_m: float, plot_depth_m: float, count: int) -> List[List[Tuple[float, float]]]:
    """Ping-pong walk paths on a ring just outside the plot, one side per worker."""
    half_w = plot_width_m / 2.0
    half_d = plot_depth_m / 2.0
    margin = 1.35
    paths: List[List[Tuple[float, float]]] = []
    for index in range(max(0, int(count))):
        side = index % 4
        offset = margin + (index // 4) * 0.9
        x = half_w + offset
        z = half_d + offset
        if side == 0:
            paths.append([(-x, z), (x, z)])
        elif side == 1:
            paths.append([(x, z), (x, -z)])
        elif side == 2:
            paths.append([(x, -z), (-x, -z)])
        else:
            paths.append([(-x, -z), (-x, z)])
    return paths


def add_workers(scene: Scene, plan: ConstructionPlan, count: Optional[int] = None) -> List[SceneNode]:
    """Add walking site workers to a building scene; returns the created nodes."""
    total = plan.brief.workers if count is None else count
    total = max(0, min(_MAX_WORKERS, int(total)))
    if total == 0:
        return []
    character = worker_character()
    for name, color in WORKER_MATERIALS.items():
        scene.ensure_material(name, color)
    paths = worker_paths(plan.brief.plot_width_m, plan.brief.plot_depth_m, total)
    fps = plan.fps or 24
    last_frame = max(0, (plan.duration_frames or 1) - 1)
    empty = Mesh()
    nodes: List[SceneNode] = []
    for index, path in enumerate(paths):
        rig = CharacterRig(
            character=character,
            path=path,
            fps=fps,
            speed=0.48 + 0.09 * (index % 3),
            phase=index * 2.7,
            stride=0.78,
            seg=6,
        )
        node = scene.add(
            SceneNode(
                name=f"worker-{index + 1}",
                mesh=empty,
                material="shirt",
                visible_from=0,
                visible_until=last_frame,
                stage="site",
                rig=rig,
            )
        )
        nodes.append(node)
    return nodes
