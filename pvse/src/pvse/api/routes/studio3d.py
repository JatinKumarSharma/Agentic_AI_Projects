"""3D Character Studio endpoints: projects, characters, animations, renders, glTF export."""

from __future__ import annotations

from typing import Any, Callable, Dict, Optional

from fastapi import APIRouter, BackgroundTasks, HTTPException, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from pvse.studio3d.service import default_service

router = APIRouter(prefix="/api/v1/studio3d", tags=["studio3d"])


class ProjectIn(BaseModel):
    name: str
    description: str = ""


class CharacterIn(BaseModel):
    name: str
    template: str = "human"
    height: float = 1.8


class PartIn(BaseModel):
    id: str
    primitive: str
    bone: str
    size: Dict[str, float] = Field(default_factory=dict)
    position: list[float] = Field(default_factory=lambda: [0.0, 0.0, 0.0])
    rotation: list[float] = Field(default_factory=lambda: [0.0, 0.0, 0.0])
    material: str = "skin"
    blend: float = 0.0


class AnimationIn(BaseModel):
    character: str
    name: str
    preset: str = "idle"
    duration: Optional[float] = None
    fps: int = 24


class RenderIn(BaseModel):
    character: str
    kind: str = "video"  # video | still
    animation: Optional[str] = None
    camera: Any = "three_quarter"
    profile: str = "preview"
    duration: Optional[float] = None
    pose: Optional[str] = None
    width: int = 640
    height: int = 360


class ExportIn(BaseModel):
    out: Optional[str] = None


def _call(fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    try:
        return fn(*args, **kwargs)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


# -- projects --------------------------------------------------------------
@router.get("/projects")
def list_projects() -> Any:
    return {"projects": default_service().list_projects()}


@router.post("/projects", status_code=201)
def create_project(body: ProjectIn) -> Any:
    return _call(default_service().create_project, body.name, body.description)


@router.get("/projects/{project}")
def get_project(project: str) -> Any:
    service = default_service()
    record = _call(service.get_project, project)
    pid = record["id"]
    return {
        "project": record,
        "characters": [
            {"id": c["id"], "name": c["name"], "parts": len(c.get("parts", []))}
            for c in service.list_characters(pid)
        ],
        "animations": [
            {"id": a["id"], "name": a.get("name"), "preset": a.get("preset"), "character": a.get("character")}
            for a in service.list_animations(pid)
        ],
        "renders": service.list_renders(pid),
    }


@router.delete("/projects/{project}")
def delete_project(project: str) -> Any:
    return {"deleted": _call(default_service().delete_project, project)}


# -- characters ------------------------------------------------------------
@router.get("/projects/{project}/characters")
def list_characters(project: str) -> Any:
    return {"characters": _call(default_service().list_characters, project)}


@router.post("/projects/{project}/characters", status_code=201)
def create_character(project: str, body: CharacterIn) -> Any:
    return _call(default_service().create_character, project, body.name, body.template, body.height)


@router.get("/projects/{project}/characters/{character}")
def get_character(project: str, character: str) -> Any:
    return _call(default_service().get_character, project, character)


@router.put("/projects/{project}/characters/{character}")
def save_character(project: str, character: str, body: Dict[str, Any]) -> Any:
    return _call(default_service().save_character, project, character, body)


@router.post("/projects/{project}/characters/{character}/parts", status_code=201)
def add_part(project: str, character: str, body: PartIn) -> Any:
    return _call(default_service().add_part, project, character, body.model_dump())


@router.delete("/projects/{project}/characters/{character}/parts/{part_id}")
def remove_part(project: str, character: str, part_id: str) -> Any:
    return _call(default_service().remove_part, project, character, part_id)


@router.post("/projects/{project}/characters/{character}/export")
def export_character(project: str, character: str, body: Optional[ExportIn] = None) -> Any:
    out = body.out if body else None
    return _call(default_service().export_gltf, project, character, out)


# -- animations ------------------------------------------------------------
@router.get("/projects/{project}/animations")
def list_animations(project: str, character: Optional[str] = None) -> Any:
    return {"animations": _call(default_service().list_animations, project, character)}


@router.post("/projects/{project}/animations", status_code=201)
def create_animation(project: str, body: AnimationIn) -> Any:
    return _call(default_service().create_animation, project, body.character, body.name,
                 body.preset, body.duration, body.fps)


# -- renders ---------------------------------------------------------------
@router.get("/projects/{project}/renders")
def list_renders(project: str) -> Any:
    return {"renders": _call(default_service().list_renders, project)}


@router.post("/projects/{project}/renders", status_code=201)
def create_render(project: str, body: RenderIn, background_tasks: BackgroundTasks) -> Any:
    service = default_service()
    if body.kind == "still":
        return _call(
            service.render_still, project, body.character,
            body.camera if isinstance(body.camera, str) else "three_quarter",
            body.pose or "rest", None, body.width, body.height,
        )
    record = _call(
        service.queue_render, project, body.character, body.animation,
        body.camera, body.profile, body.duration,
    )
    pid = _call(service.get_project, project)["id"]
    background_tasks.add_task(service.execute_render, pid, record["id"])
    return record


@router.get("/projects/{project}/renders/{render_id}")
def get_render(project: str, render_id: str) -> Any:
    return _call(default_service().get_render, project, render_id)


@router.get("/projects/{project}/renders/{render_id}/video")
def get_render_video(project: str, render_id: str) -> Any:
    store = default_service().store
    pid = _call(store.find_project, project)["id"]
    _call(store.get_render, pid, render_id)
    path = store.video_path(pid, render_id)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Video is not ready")
    return FileResponse(str(path), media_type="video/mp4", filename="video.mp4")


@router.get("/projects/{project}/renders/{render_id}/still")
def get_render_still(project: str, render_id: str) -> Any:
    store = default_service().store
    pid = _call(store.find_project, project)["id"]
    _call(store.get_render, pid, render_id)
    path = store.still_path(pid, render_id)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Still is not ready")
    return FileResponse(str(path), media_type="image/png", filename="still.png")
