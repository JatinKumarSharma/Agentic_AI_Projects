"""Compatibility router: /api/v1/productions backed by the vector line (ADR 0008).

The legacy production router stays registered and untouched; when this router is
included first, creations run on the vector line with checkpoints auto-approved
so the classic production page keeps working. Set PVSE_LEGACY_PRODUCTIONS=1 to
mount the legacy router instead.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse

from pvse.line import api as line_api
from pvse.line.models import RunRecord
from pvse.line.runner import LineError
from pvse.line.station import Station
from pvse.production.models import ProductionRequest

router = APIRouter(tags=["productions"])

STAGES = [
    ("script", "Writing the script"),
    ("storyboard", "Drawing storyboards"),
    ("render", "Rendering the video"),
]
_STAGE_STATIONS = {
    "script": ["plan"],
    "storyboard": ["storyboard", "vsdl", "preview"],
    "render": ["render", "verify"],
}
_STATION_STAGE = {station: stage for stage, ids in _STAGE_STATIONS.items() for station in ids}


def _engine() -> Any:
    engine = line_api.get_engine()
    if "vector" not in engine.lines:
        from pvse.production.vector_line import build_vector_line

        line_api.register_line(build_vector_line())
        engine = line_api.get_engine()
    return engine


def _run(production_id: str) -> RunRecord:
    try:
        run: RunRecord = _engine().get_run(production_id)
    except LineError as exc:
        raise HTTPException(status_code=404, detail="Production not found") from exc
    if run.line != "vector":
        raise HTTPException(status_code=404, detail="Production not found")
    return run


def _artifact(run: RunRecord, station_id: str) -> dict[str, Any] | None:
    artifact: dict[str, Any] | None = _engine().get_artifact(run.id, station_id)
    return artifact


def _plan(run: RunRecord) -> dict[str, Any]:
    return _artifact(run, "plan") or {}


def _overall(run: RunRecord) -> str:
    if run.status == "done":
        return "completed"
    if run.status == "failed":
        return "failed"
    if run.status == "queued":
        return "queued"
    return "running"


def _current_stage(run: RunRecord) -> str:
    failed = next((rec for rec in run.stations if rec.state == "failed"), None)
    if failed:
        return _STATION_STAGE.get(failed.id, "script")
    for rec in run.stations:
        if rec.state not in ("passed", "superseded"):
            return _STATION_STAGE.get(rec.id, "script")
    return "render"


def _stage_views(run: RunRecord) -> list[dict[str, Any]]:
    overall = _overall(run)
    current = _current_stage(run)
    current_idx = [stage for stage, _ in STAGES].index(current)
    views = []
    for idx, (stage_id, label) in enumerate(STAGES):
        if overall == "completed":
            state = "done"
        elif overall == "queued":
            state = "pending"
        elif overall == "failed":
            state = "failed" if idx == current_idx else ("done" if idx < current_idx else "pending")
        elif idx < current_idx:
            state = "done"
        elif idx == current_idx:
            state = "active"
        else:
            state = "pending"
        views.append({"id": stage_id, "label": label, "status": state})
    return views


def _scenes(run: RunRecord) -> list[dict[str, Any]]:
    plan = _plan(run)
    storyboard = _artifact(run, "storyboard") or {}
    previews = storyboard.get("previews") or []
    scenes = []
    for scene in plan.get("scenes", []):
        index = scene.get("index", 0)
        ready = index < len(previews)
        scenes.append(
            {
                "index": index,
                "title": scene.get("title", ""),
                "on_screen_text": scene.get("on_screen_text", ""),
                "narration": scene.get("narration", ""),
                "duration_seconds": scene.get("duration_seconds", 0),
                "motif": scene.get("motif", "rings"),
                "style": scene.get("style"),
                "preview_ready": ready,
                "preview_url": (
                    f"/api/v1/productions/{run.id}/scenes/{index}/preview" if ready else None
                ),
            }
        )
    return scenes


def _completed_station(run: RunRecord, ids: list[str]) -> tuple[int, int]:
    index = 0
    for rec in run.stations:
        if rec.id in ids and rec.state in ("passed", "superseded"):
            index += 1
    total = sum(1 for rec in run.stations if rec.id in ids)
    return index, total


def _progress(run: RunRecord) -> int:
    if run.status == "done":
        return 100
    done = sum(1 for rec in run.stations if rec.state in ("passed", "superseded"))
    return round(100 * done / max(1, len(run.stations)))


def _review(run: RunRecord) -> dict[str, Any] | None:
    if run.status != "awaiting_user" or not run.current:
        return None
    rec = next((r for r in run.stations if r.id == run.current), None)
    if rec is None:
        return None
    return {"station": rec.id, "title": rec.title, "run_url": f"/runs/{run.id}"}


def _detail(run: RunRecord) -> dict[str, Any]:
    plan = _plan(run)
    brief = run.brief
    overall = _overall(run)
    completed = overall == "completed"
    script = None
    if plan:
        script = {
            "title": plan.get("title", ""),
            "logline": plan.get("logline", ""),
            "scenes": plan.get("scenes", []),
        }
    failed = next((rec for rec in run.stations if rec.state == "failed"), None)
    return {
        "id": run.id,
        "title": plan.get("title") or brief.get("title") or run.title,
        "idea": brief.get("idea", ""),
        "duration_seconds": brief.get("duration_seconds", 20),
        "aspect": brief.get("aspect", "16:9"),
        "style": brief.get("style", "cinematic"),
        "styles": brief.get("styles", []),
        "style_rules": brief.get("style_rules", []),
        "language": plan.get("language") or brief.get("language") or "en",
        "status": overall,
        "stage": _current_stage(run),
        "progress": _progress(run),
        "error": run.error or (failed.error if failed else None),
        "provider": None,
        "review": _review(run),
        "created_at": run.created_at,
        "updated_at": run.updated_at,
        "stages": _stage_views(run),
        "scenes": _scenes(run),
        "script": script,
        "output_url": f"/api/v1/productions/{run.id}/output" if completed else None,
        "download_url": f"/api/v1/productions/{run.id}/download" if completed else None,
    }


def _summary(run: RunRecord) -> dict[str, Any]:
    plan = _plan(run)
    brief = run.brief
    scenes = _scenes(run)
    previews = sum(1 for scene in scenes if scene["preview_ready"])
    overall = _overall(run)
    failed = next((rec for rec in run.stations if rec.state == "failed"), None)
    return {
        "id": run.id,
        "title": plan.get("title") or brief.get("title") or run.title,
        "idea": brief.get("idea", "")[:180],
        "duration_seconds": brief.get("duration_seconds", 20),
        "aspect": brief.get("aspect", "16:9"),
        "style": brief.get("style", "cinematic"),
        "styles": brief.get("styles", []),
        "style_rules": brief.get("style_rules", []),
        "language": plan.get("language") or brief.get("language") or "en",
        "status": overall,
        "stage": _current_stage(run),
        "progress": _progress(run),
        "error": run.error or (failed.error if failed else None),
        "provider": None,
        "review": _review(run),
        "scene_count": len(scenes),
        "preview_count": previews,
        "poster_url": (
            f"/api/v1/productions/{run.id}/scenes/0/preview" if previews else None
        ),
        "created_at": run.created_at,
        "updated_at": run.updated_at,
        "output_url": f"/api/v1/productions/{run.id}/output" if overall == "completed" else None,
    }


def _approve_all(engine: Any, run: RunRecord) -> RunRecord:
    for _ in range(len(run.stations) + 3):
        if run.status != "awaiting_user" or not run.current:
            break
        rec = next((r for r in run.stations if r.id == run.current), None)
        if rec is None:
            break
        run = engine.decide(run.id, rec.id, "approve", token=rec.decision_token)
    return run


@router.post("/api/v1/productions", status_code=201)
async def create_production(request: ProductionRequest) -> JSONResponse:
    engine = _engine()
    brief = {
        "idea": request.idea,
        "title": request.title,
        "duration_seconds": float(request.duration_seconds),
        "aspect": request.aspect,
        "style": request.style,
        "styles": list(request.styles),
        "style_rules": [rule.model_dump() for rule in request.style_rules],
        "language": request.language,
        "resolution": request.resolution,
        "width": request.width,
        "height": request.height,
    }
    try:
        run = engine.create_run("vector", brief)
        run = _approve_all(engine, run)
    except LineError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return JSONResponse(status_code=201, content=_detail(run))


@router.get("/api/v1/productions")
async def list_productions(limit: int = Query(default=50, ge=1, le=200)) -> dict[str, Any]:
    engine = _engine()
    runs = [run for run in engine.list_runs() if run.line == "vector"][:limit]
    return {"productions": [_summary(run) for run in runs]}


@router.get("/api/v1/productions/{production_id}")
async def get_production(production_id: str) -> dict[str, Any]:
    return _detail(_run(production_id))


@router.get("/api/v1/productions/{production_id}/scenes/{index}/preview")
async def scene_preview(production_id: str, index: int) -> FileResponse:
    run = _run(production_id)
    storyboard = _artifact(run, "storyboard") or {}
    previews = storyboard.get("previews") or []
    if index < 0 or index >= len(previews):
        raise HTTPException(status_code=404, detail="Preview not ready")
    run_dir = _engine().store.run_dir(run.id).resolve()
    path = (run_dir / previews[index]).resolve()
    if run_dir not in path.parents or not path.exists():
        raise HTTPException(status_code=404, detail="Preview not ready")
    return FileResponse(
        path, media_type="image/svg+xml", headers={"Cache-Control": "public, max-age=300"}
    )


def _video_path(run: RunRecord) -> Path | None:
    render = _artifact(run, "render") or {}
    rel = render.get("video_rel")
    if not rel:
        return None
    run_dir = Path(_engine().store.run_dir(run.id)).resolve()
    path = Path(run_dir / rel).resolve()
    if run_dir not in path.parents or not path.exists():
        return None
    return path


def _video_response(production_id: str, download: bool) -> FileResponse:
    run = _run(production_id)
    path = _video_path(run)
    if run.status != "done" or path is None:
        raise HTTPException(status_code=409, detail="Video is not ready yet")
    if download:
        title = _plan(run).get("title") or run.title or "pvse-video"
        slug = re.sub(r"[^a-zA-Z0-9]+", "-", title).strip("-").lower()
        return FileResponse(path, media_type="video/mp4", filename=f"{slug or 'pvse-video'}.mp4")
    return FileResponse(
        path, media_type="video/mp4", headers={"Cache-Control": "public, max-age=3600"}
    )


@router.get("/api/v1/productions/{production_id}/output")
async def production_output(production_id: str) -> FileResponse:
    return _video_response(production_id, download=False)


@router.get("/api/v1/productions/{production_id}/download")
async def production_download(production_id: str) -> FileResponse:
    return _video_response(production_id, download=True)
