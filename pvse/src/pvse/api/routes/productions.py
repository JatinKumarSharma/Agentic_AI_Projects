"""Production endpoints: create, list, inspect, previews and output video."""

from __future__ import annotations

import os
import re
import shutil
from pathlib import Path

from typing import Any, Optional, cast

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse

from pvse import paths
from pvse.production.models import ProductionRequest
from pvse.production.pipeline import ProductionPipeline
from pvse.production.store import ProductionStore

router = APIRouter(tags=["productions"])

_pipeline: ProductionPipeline | None = None

STAGES = [
    ("script", "Writing the script"),
    ("storyboard", "Drawing storyboards"),
    ("render", "Rendering the video"),
]
_STAGE_ORDER = [stage_id for stage_id, _ in STAGES]


def data_dir() -> Path:
    return paths.data_root()


def get_pipeline() -> ProductionPipeline:
    global _pipeline
    if _pipeline is None:
        root = data_dir()
        root.mkdir(parents=True, exist_ok=True)
        pipeline = ProductionPipeline(ProductionStore(root / "pvse.db"), root)
        pipeline.recover_interrupted()
        _pipeline = pipeline
    return _pipeline


def reset_pipeline() -> None:
    global _pipeline
    if _pipeline is not None:
        _pipeline.store.close()
    _pipeline = None


def _stage_views(record: dict[str, Any]) -> list[dict[str, Any]]:
    status = record.get("status")
    current = record.get("stage") or "script"
    current_idx = _STAGE_ORDER.index(current) if current in _STAGE_ORDER else 0
    views = []
    for idx, (stage_id, label) in enumerate(STAGES):
        if status == "completed":
            state = "done"
        elif status == "queued":
            state = "pending"
        elif status == "failed":
            state = "failed" if idx == current_idx else ("done" if idx < current_idx else "pending")
        elif idx < current_idx:
            state = "done"
        elif idx == current_idx:
            state = "active"
        else:
            state = "pending"
        views.append({"id": stage_id, "label": label, "status": state})
    return views


def _scene_views(record: dict[str, Any]) -> list[dict[str, Any]]:
    scenes = record.get("scenes_json") or []
    production_id = record["id"]
    views = []
    for scene in scenes:
        index = scene.get("index", 0)
        ready = bool(scene.get("preview_ready"))
        views.append(
            {
                "index": index,
                "title": scene.get("title", ""),
                "on_screen_text": scene.get("on_screen_text", ""),
                "narration": scene.get("narration", ""),
                "duration_seconds": scene.get("duration_seconds", 0),
                "motif": scene.get("motif", "rings"),
                "preview_ready": ready,
                "preview_url": (
                    f"/api/v1/productions/{production_id}/scenes/{index}/preview" if ready else None
                ),
            }
        )
    return views


def _detail(record: dict[str, Any]) -> dict[str, Any]:
    production_id = record["id"]
    completed = record["status"] == "completed"
    return {
        "id": production_id,
        "title": record.get("title") or "",
        "idea": record["idea"],
        "duration_seconds": record["duration_seconds"],
        "aspect": record["aspect"],
        "style": record["style"],
        "status": record["status"],
        "stage": record["stage"],
        "progress": record["progress"],
        "error": record.get("error"),
        "provider": record.get("provider"),
        "created_at": record["created_at"],
        "updated_at": record["updated_at"],
        "stages": _stage_views(record),
        "scenes": _scene_views(record),
        "script": record.get("script_json"),
        "output_url": f"/api/v1/productions/{production_id}/output" if completed else None,
        "download_url": f"/api/v1/productions/{production_id}/download" if completed else None,
    }


def _summary(record: dict[str, Any]) -> dict[str, Any]:
    production_id = record["id"]
    scenes = record.get("scenes_json") or []
    previews = sum(1 for scene in scenes if scene.get("preview_ready"))
    return {
        "id": production_id,
        "title": record.get("title") or "",
        "idea": record["idea"][:180],
        "duration_seconds": record["duration_seconds"],
        "aspect": record["aspect"],
        "style": record["style"],
        "status": record["status"],
        "stage": record["stage"],
        "progress": record["progress"],
        "error": record.get("error"),
        "provider": record.get("provider"),
        "scene_count": len(scenes),
        "preview_count": previews,
        "poster_url": (
            f"/api/v1/productions/{production_id}/scenes/0/preview" if previews else None
        ),
        "created_at": record["created_at"],
        "updated_at": record["updated_at"],
        "output_url": (
            f"/api/v1/productions/{production_id}/output"
            if record["status"] == "completed"
            else None
        ),
    }


def _require_record(production_id: str) -> dict[str, Any]:
    record = get_pipeline().store.get(production_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Production not found")
    return record


@router.post("/api/v1/productions", status_code=201)
async def create_production(request: ProductionRequest, http_request: Request = cast(Request, None)) -> JSONResponse:
    authenticated = bool(getattr(getattr(http_request, "state", None), "authenticated", False))
    record = await get_pipeline().submit(request, authenticated=authenticated)
    return JSONResponse(status_code=201, content=_detail(record))


@router.get("/api/v1/productions")
async def list_productions(limit: int = Query(default=50, ge=1, le=200)) -> dict[str, Any]:
    records = get_pipeline().store.list(limit=limit)
    return {"productions": [_summary(record) for record in records]}


@router.get("/api/v1/productions/{production_id}")
async def get_production(production_id: str) -> dict[str, Any]:
    return _detail(_require_record(production_id))


@router.delete("/api/v1/productions/{production_id}")
async def delete_production(production_id: str) -> dict[str, Any]:
    pipeline = get_pipeline()
    record = _require_record(production_id)
    if record.get("status") in ("queued", "running"):
        raise HTTPException(status_code=409, detail="Production is still working; wait for it to finish before deleting")
    deleted = pipeline.store.delete(production_id)
    directory = pipeline.data_dir / "productions" / production_id
    if directory.is_dir():
        shutil.rmtree(directory, ignore_errors=True)
    return {"deleted": deleted}


@router.get("/api/v1/productions/{production_id}/scenes/{index}/preview")
async def scene_preview(production_id: str, index: int) -> FileResponse:
    _require_record(production_id)
    path = get_pipeline().preview_path(production_id, index)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Preview not ready")
    return FileResponse(
        path, media_type="image/svg+xml", headers={"Cache-Control": "public, max-age=300"}
    )


def _video_response(production_id: str, download: bool) -> FileResponse:
    record = _require_record(production_id)
    path = get_pipeline().video_path(record)
    if record["status"] != "completed" or path is None or not path.exists():
        raise HTTPException(status_code=409, detail="Video is not ready yet")
    if download:
        slug = re.sub(r"[^a-zA-Z0-9]+", "-", record.get("title") or "pvse-video").strip("-").lower()
        return FileResponse(
            path, media_type="video/mp4", filename=f"{slug or 'pvse-video'}.mp4"
        )
    return FileResponse(
        path, media_type="video/mp4", headers={"Cache-Control": "public, max-age=3600"}
    )


@router.get("/api/v1/productions/{production_id}/output")
async def production_output(production_id: str) -> FileResponse:
    return _video_response(production_id, download=False)


@router.get("/api/v1/productions/{production_id}/download")
async def production_download(production_id: str) -> FileResponse:
    return _video_response(production_id, download=True)
