"""Service facade: projects, characters, animations, renders and exports."""

import asyncio
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from .animation import PRESET_NAMES, AnimationClip, make_preset, sample_pose
from .camera import VIEWS
from .character import (
    CharacterBuilder,
    CharacterDef,
    Part,
    build_character,
    validate_character,
)
from .gltf import export_gltf as write_gltf
from .pose import Pose
from .renderer import PROFILES, render_animation, render_still as write_still
from .store import ProjectStore, slug


class Studio3DService:
    def __init__(self, store: Optional[ProjectStore] = None):
        self.store = store or ProjectStore()
        self._tasks: set[Any] = set()

    # -- projects ----------------------------------------------------------
    def create_project(self, name: str, description: str = "") -> dict[str, Any]:
        return self.store.create_project(name, description)

    def list_projects(self) -> List[dict[str, Any]]:
        return self.store.list_projects()

    def get_project(self, ident: str) -> dict[str, Any]:
        return self.store.find_project(ident)

    def delete_project(self, ident: str) -> bool:
        project = self.get_project(ident)
        return self.store.delete_project(project["id"])

    # -- characters --------------------------------------------------------
    def create_character(
        self, project: str, name: str, template: str = "human", height: float = 1.8
    ) -> dict[str, Any]:
        project_rec = self.get_project(project)
        pid = project_rec["id"]
        if not str(name or "").strip():
            raise ValueError("Character name is required")
        defn = build_character(name, template=template, height=float(height))
        errors = validate_character(defn)
        if errors:
            raise ValueError("; ".join(errors))
        base = slug(name, "character")
        existing = {c.get("id") for c in self.store.list_characters(pid)}
        cid = base
        n = 2
        while cid in existing:
            cid = f"{base}-{n}"
            n += 1
        defn.id = cid
        return self.store.save_character(pid, defn.to_dict())

    def list_characters(self, project: str) -> List[dict[str, Any]]:
        return self.store.list_characters(self.get_project(project)["id"])

    def get_character(self, project: str, character: str) -> dict[str, Any]:
        pid = self.get_project(project)["id"]
        return self.store.find_character(pid, character)

    def character_def(self, project: str, character: str) -> CharacterDef:
        return CharacterDef.from_dict(self.get_character(project, character))

    def save_character(self, project: str, cid: str, data: Union[dict[str, Any], CharacterDef]) -> dict[str, Any]:
        pid = self.get_project(project)["id"]
        payload = data.to_dict() if isinstance(data, CharacterDef) else dict(data)
        payload["id"] = cid
        defn = CharacterDef.from_dict(payload)
        errors = validate_character(defn)
        if errors:
            raise ValueError("; ".join(errors))
        return self.store.save_character(pid, payload)

    def add_part(self, project: str, character: str, part: Union[dict[str, Any], Part]) -> dict[str, Any]:
        pid = self.get_project(project)["id"]
        record = self.store.find_character(pid, character)
        defn = CharacterDef.from_dict(record)
        new_part = Part.from_dict(part) if isinstance(part, dict) else part
        builder = CharacterBuilder(defn.name, defn.height)
        builder.defn = defn
        builder.add_part(new_part)
        updated = builder.build()
        updated.id = record["id"]
        payload = updated.to_dict()
        errors = validate_character(updated)
        if errors:
            raise ValueError("; ".join(errors))
        return self.store.save_character(pid, payload)

    def remove_part(self, project: str, character: str, part_id: str) -> dict[str, Any]:
        pid = self.get_project(project)["id"]
        record = self.store.find_character(pid, character)
        defn = CharacterDef.from_dict(record)
        builder = CharacterBuilder(defn.name, defn.height)
        builder.defn = defn
        builder.remove_part(part_id)
        updated = builder.build()
        updated.id = record["id"]
        payload = updated.to_dict()
        errors = validate_character(updated)
        if errors:
            raise ValueError("; ".join(errors))
        return self.store.save_character(pid, payload)

    # -- animations --------------------------------------------------------
    def create_animation(
        self,
        project: str,
        character: str,
        name: str,
        preset: str = "idle",
        duration: Optional[float] = None,
        fps: int = 24,
    ) -> dict[str, Any]:
        pid = self.get_project(project)["id"]
        char = self.store.find_character(pid, character)
        clip = make_preset(preset, duration=duration, fps=int(fps))
        clip.id = slug(name, "animation")
        clip.character = char["id"]
        data = clip.to_dict()
        data["name"] = str(name)
        data["preset"] = preset
        return self.store.save_animation(pid, data)

    def list_animations(self, project: str, character: Optional[str] = None) -> List[dict[str, Any]]:
        pid = self.get_project(project)["id"]
        cid = None
        if character:
            cid = self.store.find_character(pid, character)["id"]
        return self.store.list_animations(pid, cid)

    def get_animation(self, project: str, animation: str, character: Optional[str] = None) -> dict[str, Any]:
        pid = self.get_project(project)["id"]
        cid = self.store.find_character(pid, character)["id"] if character else None
        return self.store.find_animation(pid, animation, cid)

    # -- renders -----------------------------------------------------------
    def _build_request(
        self,
        pid: str,
        character: str,
        animation: Optional[str],
        camera: Any,
        profile: str,
        duration: Optional[float],
        kind: str,
        pose: Optional[str] = None,
    ) -> Dict[str, Any]:
        if profile not in PROFILES:
            raise ValueError(f"Unknown render profile: {profile}")
        char = self.store.find_character(pid, character)
        clip: Optional[AnimationClip] = None
        anim_id = None
        if animation and animation != "-":
            anim = self.store.find_animation(pid, animation, char["id"])
            clip = AnimationClip.from_dict(anim)
            anim_id = anim["id"]
            if duration is not None:
                clip.duration = float(duration)
        elif kind == "video":
            clip = AnimationClip(id="rest", character=char["id"], fps=24,
                                 duration=float(duration if duration is not None else 3.0), tracks=[])
            clip.loop = True
        if isinstance(camera, str) and camera not in VIEWS:
            raise ValueError(f"Unknown camera view: {camera}")
        return {
            "kind": kind,
            "character": char["id"],
            "animation": anim_id,
            "camera": camera if camera else "three_quarter",
            "profile": profile,
            "duration": float(duration) if duration is not None else (clip.duration if clip else None),
            "pose": pose,
        }

    def render(
        self,
        project: str,
        character: str,
        animation: Optional[str] = None,
        camera: Any = "three_quarter",
        profile: str = "preview",
        duration: Optional[float] = None,
    ) -> dict[str, Any]:
        """Run a video render synchronously and return the final render record."""
        pid = self.get_project(project)["id"]
        request = self._build_request(pid, character, animation, camera, profile, duration, "video")
        record = self.store.create_render(pid, request)
        return self._execute(pid, record["id"])

    def queue_render(
        self,
        project: str,
        character: str,
        animation: Optional[str] = None,
        camera: Any = "three_quarter",
        profile: str = "preview",
        duration: Optional[float] = None,
    ) -> dict[str, Any]:
        """Validate and create a queued video render record; run it with execute_render."""
        pid = self.get_project(project)["id"]
        request = self._build_request(pid, character, animation, camera, profile, duration, "video")
        return self.store.create_render(pid, request)

    def execute_render(self, project_id: str, render_id: str) -> dict[str, Any]:
        """Run a queued render record to completion (used by the API background task)."""
        return self._execute(project_id, render_id)

    def render_async(
        self,
        project: str,
        character: str,
        animation: Optional[str] = None,
        camera: Any = "three_quarter",
        profile: str = "preview",
        duration: Optional[float] = None,
    ) -> dict[str, Any]:
        """Queue a video render and run it in a worker thread; returns the queued record."""
        record = self.queue_render(project, character, animation, camera, profile, duration)
        pid = self.get_project(project)["id"]
        rid = record["id"]

        async def _runner() -> None:
            await asyncio.to_thread(self._execute, pid, rid)

        try:
            loop = asyncio.get_running_loop()
            task = loop.create_task(_runner())
            self._tasks.add(task)
            task.add_done_callback(self._tasks.discard)
        except RuntimeError:
            self._execute(pid, rid)
        return record

    def _execute(self, pid: str, rid: str) -> dict[str, Any]:
        record = self.store.get_render(pid, rid)
        try:
            self.store.update_render(pid, rid, status="rendering")
            char_record = self.store.load_character(pid, record["character"])
            defn = CharacterDef.from_dict(char_record)
            out_dir = self.store.render_dir(pid, rid)
            if record.get("kind") == "still":
                pose_name = record.get("pose") or "rest"
                pose = defn.poses.get(pose_name) or Pose(pose_name)
                width = int(record.get("width") or 640)
                height = int(record.get("height") or 360)
                out = write_still(
                    defn, pose, str(self.store.still_path(pid, rid)),
                    camera=record.get("camera") or "three_quarter",
                    width=width, height=height, ground=True,
                )
                return self.store.update_render(pid, rid, status="completed", still_path=out)

            clip_id = record.get("animation")
            if clip_id:
                clip = AnimationClip.from_dict(self.store.load_animation(pid, clip_id))
                if record.get("duration") is not None and abs(clip.duration - float(record["duration"])) > 1e-6:
                    clip.duration = float(record["duration"])
            else:
                d = float(record.get("duration") or 3.0)
                clip = AnimationClip(id="rest", character=defn.id, fps=24, duration=d, loop=True, tracks=[])
            profile = record.get("profile") or "preview"
            camera = record.get("camera") or "three_quarter"
            from pvse.gpu import config as gpu_config

            mode = gpu_config.effective_mode()
            backend = "local"
            if mode != "off" and (gpu_config.can_use_remote()[0] or mode == "kaggle"):
                from pvse.gpu.dispatcher import render_character_remote

                result = render_character_remote(
                    defn, clip, out_dir,
                    profile=profile, camera=camera, ground=True,
                    allow_local=(mode != "kaggle"),
                )
                backend = str(result.get("backend") or backend)
            else:
                result = render_animation(
                    defn, clip, str(out_dir),
                    profile=profile, camera=camera, ground=True,
                )
            video = str(self.store.video_path(pid, rid))
            fields = {
                "status": "completed",
                "frames": result["frames"], "fps": result["fps"],
                "width": result["width"], "height": result["height"],
                "seconds": result["seconds"], "video_path": video,
                "backend": backend,
            }
            if result.get("fallback_reason"):
                fields["note"] = f"Kaggle GPU render failed ({result['fallback_reason']}); rendered locally."
            return self.store.update_render(pid, rid, **fields)
        except Exception as exc:  # recorded on the render so the API can report it
            self.store.update_render(pid, rid, status="failed", error=str(exc))
            raise

    def get_render(self, project: str, render_id: str) -> dict[str, Any]:
        pid = self.get_project(project)["id"]
        return self.store.get_render(pid, render_id)

    def list_renders(self, project: str) -> List[dict[str, Any]]:
        return self.store.list_renders(self.get_project(project)["id"])

    def render_still(
        self,
        project: str,
        character: str,
        view: str = "three_quarter",
        pose: str = "rest",
        out: Optional[str] = None,
        width: int = 640,
        height: int = 360,
    ) -> dict[str, Any]:
        pid = self.get_project(project)["id"]
        request = self._build_request(pid, character, None, view, "preview", None, "still", pose=pose)
        request["width"] = width
        request["height"] = height
        record = self.store.create_render(pid, request)
        done = self._execute(pid, record["id"])
        if out:
            target = Path(out)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(Path(done["still_path"]).read_bytes())
            done = dict(done, still_path=str(target))
        return done

    def export_gltf(self, project: str, character: str, out: Optional[str] = None) -> dict[str, Any]:
        pid = self.get_project(project)["id"]
        char = self.store.find_character(pid, character)
        defn = CharacterDef.from_dict(char)
        target = Path(out) if out else self.store.export_dir(pid) / f"{char['id']}.gltf"
        if target.suffix.lower() != ".gltf":
            target = target.with_name(target.name + ".gltf")
        path = write_gltf(defn, str(target))
        return {"path": path, "binary": str(Path(path).with_suffix(".bin"))}


def default_service() -> Studio3DService:
    return Studio3DService(ProjectStore())


__all__ = ["Studio3DService", "default_service", "PRESET_NAMES", "PROFILES"]
