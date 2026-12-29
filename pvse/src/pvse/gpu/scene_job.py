"""Serialise render jobs to/from plain JSON (job version 1).

The worker in the Kaggle kernel rebuilds the same Scene/Timeline/CameraTrack (or
CharacterDef/AnimationClip) the local renderer would use, so both paths run one renderer.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict, Optional

from pvse.scene3d.camera import Camera as SceneCamera
from pvse.scene3d.camera import CameraTrack
from pvse.scene3d.rig import CharacterRig
from pvse.scene3d.scene import Ground, Overlay, Scene, SceneNode
from pvse.scene3d.timeline import Timeline
from pvse.studio3d.animation import AnimationClip
from pvse.studio3d.camera import Camera as StudioCamera
from pvse.studio3d.character import CharacterDef
from pvse.studio3d.material import Material
from pvse.studio3d.mesh import Mesh

JOB_VERSION = 1


def _vec3(raw: Any) -> tuple[float, float, float]:
    return (float(raw[0]), float(raw[1]), float(raw[2]))


def _mesh_to_dict(mesh: Mesh) -> dict[str, Any]:
    return {
        "vertices": [list(v) for v in mesh.vertices],
        "faces": [list(f) for f in mesh.faces],
        "material": mesh.material,
    }


def _mesh_from_dict(data: dict[str, Any]) -> Mesh:
    return Mesh(
        vertices=[_vec3(v) for v in data.get("vertices", [])],
        faces=[tuple(int(i) for i in f) for f in data.get("faces", [])],
        material=str(data.get("material", "default")),
    )


def _camera_to_dict(cam: Any) -> dict[str, Any]:
    return {"position": list(cam.position), "target": list(cam.target), "fov_deg": cam.fov_deg}


def _scene_camera_from_dict(data: dict[str, Any]) -> SceneCamera:
    return SceneCamera(
        position=_vec3(data["position"]),
        target=_vec3(data["target"]),
        fov_deg=float(data["fov_deg"]),
    )


def scene_to_job(
    scene: Scene,
    timeline: Timeline,
    camera_track: CameraTrack,
    width: int,
    height: int,
    *,
    output: str = "video.mp4",
) -> dict[str, Any]:
    meshes: list[dict[str, Any]] = []
    mesh_ids: Dict[int, int] = {}
    nodes: list[dict[str, Any]] = []
    for node in scene.nodes:
        key = id(node.mesh)
        if key not in mesh_ids:
            mesh_ids[key] = len(meshes)
            meshes.append(_mesh_to_dict(node.mesh))
        nodes.append(
            {
                "name": node.name,
                "mesh": mesh_ids[key],
                "position": list(node.position),
                "rotation": list(node.rotation),
                "scale": list(node.scale),
                "material": node.material,
                "visible_from": node.visible_from,
                "visible_until": node.visible_until,
                "appear_frame": node.appear_frame,
                "stage": node.stage,
                "face_materials": list(node.face_materials) if node.face_materials is not None else None,
                "rig": node.rig.to_dict() if node.rig is not None else None,
                "opacity_keyframes": (
                    [[int(f), float(v)] for f, v in node.opacity_keyframes]
                    if node.opacity_keyframes is not None
                    else None
                ),
            }
        )
    ground = None
    if scene.ground is not None:
        ground = asdict(scene.ground)
    return {
        "version": JOB_VERSION,
        "kind": "scene_video",
        "width": int(width),
        "height": int(height),
        "output": output,
        "timeline": {"fps": int(timeline.fps), "duration_frames": int(timeline.duration_frames)},
        "scene": {
            "meshes": meshes,
            "nodes": nodes,
            "materials": {name: asdict(mat) for name, mat in scene.materials.items()},
            "overlays": [asdict(o) for o in scene.overlays],
            "background": list(scene.background),
            "ground": ground,
            "light_dir": [float(c) for c in scene.light_dir],
        },
        "camera_track": [
            {"frame": int(frame), "camera": _camera_to_dict(cam)} for frame, cam in camera_track.keyframes
        ],
    }


@dataclass
class SceneJobData:
    scene: Scene
    timeline: Timeline
    camera_track: CameraTrack
    width: int
    height: int
    output: str


def scene_from_job(job: dict[str, Any]) -> SceneJobData:
    if job.get("kind") != "scene_video":
        raise ValueError(f"Expected a scene_video job, got {job.get('kind')!r}")
    data = job["scene"]
    meshes = [_mesh_from_dict(m) for m in data.get("meshes", [])]
    nodes = [
        SceneNode(
            name=str(n.get("name", "")),
            mesh=meshes[int(n["mesh"])],
            position=_vec3(n.get("position", (0.0, 0.0, 0.0))),
            rotation=_vec3(n.get("rotation", (0.0, 0.0, 0.0))),
            scale=_vec3(n.get("scale", (1.0, 1.0, 1.0))),
            material=str(n.get("material", "default")),
            visible_from=n.get("visible_from"),
            visible_until=n.get("visible_until"),
            appear_frame=n.get("appear_frame"),
            stage=str(n.get("stage", "")),
            face_materials=n.get("face_materials"),
            rig=CharacterRig.from_dict(n["rig"]) if n.get("rig") else None,
            opacity_keyframes=(
                [(int(f), float(v)) for f, v in n["opacity_keyframes"]]
                if n.get("opacity_keyframes")
                else None
            ),
        )
        for n in data.get("nodes", [])
    ]
    materials = {
        name: Material(**mat) for name, mat in (data.get("materials") or {}).items()
    }
    overlays = [Overlay(**o) for o in data.get("overlays", [])]
    bg_raw = data.get("background", (18, 20, 28))
    background = (int(bg_raw[0]), int(bg_raw[1]), int(bg_raw[2]))
    ground = Ground(**data["ground"]) if data.get("ground") else None
    light_dir = _vec3(data.get("light_dir", (-0.4, 0.8, 0.7)))
    scene = Scene(
        nodes=nodes,
        materials=materials,
        overlays=overlays,
        background=background,
        ground=ground,
        light_dir=light_dir,
    )
    tl = job.get("timeline") or {}
    timeline = Timeline(fps=int(tl.get("fps", 24)), duration_frames=int(tl.get("duration_frames", 0)))
    track = CameraTrack()
    for item in job.get("camera_track") or []:
        track.add(int(item["frame"]), _scene_camera_from_dict(item["camera"]))
    return SceneJobData(
        scene=scene,
        timeline=timeline,
        camera_track=track,
        width=int(job["width"]),
        height=int(job["height"]),
        output=str(job.get("output") or "video.mp4"),
    )


def make_character_job(
    defn: CharacterDef,
    clip: AnimationClip,
    *,
    profile: str = "preview",
    camera: Any = None,
    ground: bool = False,
    output: str = "video.mp4",
) -> dict[str, Any]:
    if isinstance(camera, str) or camera is None:
        cam_spec: Any = camera
    else:
        cam_spec = _camera_to_dict(camera)
    return {
        "version": JOB_VERSION,
        "kind": "character_video",
        "output": output,
        "character": defn.to_dict(),
        "clip": clip.to_dict(),
        "profile": profile,
        "camera": cam_spec,
        "ground": bool(ground),
    }


@dataclass
class CharacterJobData:
    defn: CharacterDef
    clip: AnimationClip
    profile: str
    camera: Any
    ground: bool
    output: str


def character_from_job(job: dict[str, Any]) -> CharacterJobData:
    if job.get("kind") != "character_video":
        raise ValueError(f"Expected a character_video job, got {job.get('kind')!r}")
    camera = job.get("camera")
    if isinstance(camera, dict):
        camera = StudioCamera(
            position=_vec3(camera["position"]),
            target=_vec3(camera["target"]),
            fov_deg=float(camera["fov_deg"]),
        )
    return CharacterJobData(
        defn=CharacterDef.from_dict(job["character"]),
        clip=AnimationClip.from_dict(job["clip"]),
        profile=str(job.get("profile") or "preview"),
        camera=camera,
        ground=bool(job.get("ground", False)),
        output=str(job.get("output") or "video.mp4"),
    )
