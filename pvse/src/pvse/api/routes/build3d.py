"""Building Studio endpoints: catalog, plan, previews, stills and video render."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from pvse.build3d.models import FACING_DEGREES, BuildingBrief
from pvse.build3d.planner import (
    CATALOG,
    COLOR_MATERIALS,
    MATERIAL_PRESETS,
    QUESTIONS,
    SERVICE_CATALOG,
    SWATCH_OPTIONS,
    SWATCHES,
    check_plan,
    plan_preview_svg,
)
from pvse.build3d.sun import SUN_HOURS
from pvse.build3d.service import get_store
from pvse.build3d.world import build_walkthrough

router = APIRouter(prefix="/api/v1/build3d", tags=["build3d"])


class PlanRequest(BuildingBrief):
    title: str | None = None


class RenderRequest(BaseModel):
    width: int | None = None
    height: int | None = None


def _project(project_id: str) -> Path:
    store = get_store()
    try:
        directory = store.project_dir(project_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Project not found") from exc
    if not (directory / "plan.json").exists():
        raise HTTPException(status_code=404, detail="Project not found")
    return directory


def _plan_detail(project_id: str) -> dict[str, Any]:
    store = get_store()
    plan = store.get_plan(project_id)
    job = store.get_job(project_id)
    directory = store.project_dir(project_id)
    stills_dir = directory / "stills"
    stills = (
        sorted(path.name for path in stills_dir.glob("*.png"))
        if stills_dir.exists()
        else []
    )
    return {
        "id": project_id,
        "title": plan.title,
        "brief": plan.brief.model_dump(mode="json"),
        "grid": plan.grid.model_dump(mode="json"),
        "summary": plan.summary,
        "total_days": plan.total_days,
        "duration_frames": plan.duration_frames,
        "fps": plan.fps,
        "footprint_m": list(plan.footprint_m),
        "total_height_m": plan.total_height_m,
        "courses_per_floor": plan.courses_per_floor,
        "stages": [stage.model_dump(mode="json") for stage in plan.stages],
        "issues": [issue.model_dump(mode="json") for issue in check_plan(plan)],
        "preview_url": f"/api/v1/build3d/projects/{project_id}/preview.svg",
        "world_url": f"/api/v1/build3d/projects/{project_id}/world",
        "stills": [
            f"/api/v1/build3d/projects/{project_id}/stills/{name}" for name in stills
        ],
        "video_url": (
            f"/api/v1/build3d/projects/{project_id}/video"
            if (directory / "build.mp4").exists()
            else None
        ),
        "render": job.to_dict() if job else None,
    }


@router.get("/catalog")
def catalog() -> dict[str, Any]:
    return {
        "parameters": CATALOG,
        "questions": QUESTIONS,
        "defaults": BuildingBrief().model_dump(mode="json"),
        "services": SERVICE_CATALOG,
        "colors": COLOR_MATERIALS,
        "swatches": SWATCHES,
        "swatch_options": SWATCH_OPTIONS,
        "material_presets": MATERIAL_PRESETS,
        "facings": list(FACING_DEGREES),
        "sun_times": [{"id": key, "label": key.capitalize(), "hour": hour} for key, hour in SUN_HOURS.items()],
        "unit_systems": [
            {"id": "metric", "label": "Metric (m / cm)"},
            {"id": "imperial", "label": "Imperial (ft / in)"},
        ],
    }


@router.post("/plan", status_code=201)
def create_plan(request: PlanRequest) -> dict[str, Any]:
    store = get_store()
    brief = BuildingBrief(**request.model_dump(exclude={"title"}))
    try:
        project_id, _plan = store.create(brief, request.title)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _plan_detail(project_id)


@router.get("/projects")
def list_projects() -> dict[str, Any]:
    return {"projects": get_store().list_projects()}


@router.get("/projects/{project_id}")
def get_project(project_id: str) -> dict[str, Any]:
    _project(project_id)
    return _plan_detail(project_id)


@router.delete("/projects/{project_id}")
def delete_project(project_id: str) -> dict[str, Any]:
    _project(project_id)
    try:
        deleted = get_store().delete_project(project_id)
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"deleted": deleted}


@router.get("/projects/{project_id}/world")
def project_world(project_id: str) -> dict[str, Any]:
    _project(project_id)
    plan = get_store().get_plan(project_id)
    return build_walkthrough(plan)


@router.get("/projects/{project_id}/preview.svg")
def project_preview(project_id: str) -> PlainTextResponse:
    _project(project_id)
    plan = get_store().get_plan(project_id)
    return PlainTextResponse(plan_preview_svg(plan), media_type="image/svg+xml")


@router.get("/projects/{project_id}/stills/{name}")
def project_still(project_id: str, name: str) -> FileResponse:
    directory = _project(project_id)
    if "/" in name or "\\" in name or ".." in name:
        raise HTTPException(status_code=404, detail="Still not found")
    path = directory / "stills" / name
    if not path.exists():
        raise HTTPException(status_code=404, detail="Still not found")
    return FileResponse(path, media_type="image/png", headers={"Cache-Control": "public, max-age=300"})


@router.post("/projects/{project_id}/stills")
def render_stills(project_id: str) -> dict[str, Any]:
    _project(project_id)
    store = get_store()
    store.render_stills(project_id)
    return _plan_detail(project_id)


@router.post("/projects/{project_id}/render", status_code=202)
def start_render(project_id: str, request: RenderRequest | None = None) -> dict[str, Any]:
    _project(project_id)
    store = get_store()
    job = store.get_job(project_id)
    if job is not None and job.status in ("queued", "rendering"):
        return job.to_dict()
    body = request or RenderRequest()
    job = store.start_render(project_id, body.width, body.height)
    return job.to_dict()


@router.get("/projects/{project_id}/render")
def render_status(project_id: str) -> dict[str, Any]:
    _project(project_id)
    job = get_store().get_job(project_id)
    if job is None:
        return {"id": project_id, "status": "none", "progress": 0, "total_frames": 0, "error": None}
    return job.to_dict()


@router.post("/projects/{project_id}/render/cancel")
def cancel_render(project_id: str) -> dict[str, Any]:
    _project(project_id)
    job = get_store().get_job(project_id)
    if job is not None:
        job.cancel()
        return job.to_dict()
    return {"id": project_id, "status": "none", "progress": 0, "total_frames": 0, "error": None}


@router.get("/projects/{project_id}/video")
def project_video(project_id: str) -> FileResponse:
    directory = _project(project_id)
    path = directory / "build.mp4"
    if not path.exists():
        raise HTTPException(status_code=409, detail="Video is not ready yet")
    return FileResponse(path, media_type="video/mp4", headers={"Cache-Control": "public, max-age=3600"})
