"""
PVSE Embedded Backend - Local-first FastAPI server for PVSE Studio desktop app.
Provides working API endpoints for the UI to use during local development.
"""

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional
from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn
import os

app = FastAPI(title="PVSE Embedded Backend", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# In-memory storage (local-first)
# ---------------------------------------------------------------------------

projects: Dict[str, dict] = {}
scenes: Dict[str, dict] = {}
assets: Dict[str, dict] = {}
render_jobs: Dict[str, dict] = {}
approvals: Dict[str, dict] = {}


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class ProjectCreate(BaseModel):
    name: str
    slug: str
    description: str = ""
    settings: dict = {}


class ProjectResponse(BaseModel):
    project_id: str
    name: str
    slug: str
    description: str
    owner_id: str
    status: str
    settings: dict
    created_at: str
    updated_at: str


class SceneCreate(BaseModel):
    title: str
    duration_frames: int
    frame_rate: int
    canvas_width: int
    canvas_height: int
    background_color: str = "#000000"
    vsdl_document: dict


class SceneResponse(BaseModel):
    scene_id: str
    sequence_id: str
    title: str
    status: str
    vsdl_version: str


class AssetCreate(BaseModel):
    type: str
    name: str
    description: str = ""


class AssetResponse(BaseModel):
    asset_id: str
    project_id: str
    type: str
    name: str
    status: str


class ShotCreate(BaseModel):
    shot_index: int
    start_frame: int
    end_frame: int
    camera_config: dict
    layer_refs: list


class ShotResponse(BaseModel):
    shot_id: str
    scene_id: str
    shot_index: int
    start_frame: int
    end_frame: int


class RenderRequest(BaseModel):
    renderer_id: str = "remotion"
    profile_name: str = "preview"
    priority: int = 0


class RenderResponse(BaseModel):
    job_id: str
    status: str
    input_hash: str
    cached: bool


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------

@app.get("/api/v1/health")
async def health():
    return {"status": "healthy", "service": "pvse-embedded"}


# ---------------------------------------------------------------------------
# Projects
# ---------------------------------------------------------------------------

@app.get("/api/v1/projects/")
async def list_projects():
    return list(projects.values())


@app.post("/api/v1/projects/", response_model=ProjectResponse, status_code=201)
async def create_project(project: ProjectCreate):
    pid = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()
    proj = {
        "project_id": pid,
        "name": project.name,
        "slug": project.slug,
        "description": project.description,
        "owner_id": str(uuid.uuid4()),
        "status": "active",
        "settings": project.settings,
        "created_at": now,
        "updated_at": now,
    }
    projects[pid] = proj
    return proj


@app.get("/api/v1/projects/{project_id}", response_model=ProjectResponse)
async def get_project(project_id: str):
    if project_id not in projects:
        raise HTTPException(status_code=404, detail="Project not found")
    return projects[project_id]


@app.patch("/api/v1/projects/{project_id}", response_model=ProjectResponse)
async def update_project(project_id: str, updates: dict):
    if project_id not in projects:
        raise HTTPException(status_code=404, detail="Project not found")
    projects[project_id].update(updates)
    projects[project_id]["updated_at"] = datetime.utcnow().isoformat()
    return projects[project_id]


@app.delete("/api/v1/projects/{project_id}", status_code=204)
async def archive_project(project_id: str):
    if project_id in projects:
        del projects[project_id]
    return


# ---------------------------------------------------------------------------
# Scenes
# ---------------------------------------------------------------------------

@app.get("/api/v1/projects/{project_id}/scenes/")
async def list_scenes(project_id: str):
    return [s for s in scenes.values() if s.get("project_id") == project_id]


@app.post("/api/v1/scenes/", response_model=SceneResponse, status_code=201)
async def create_scene(scene: SceneCreate):
    sid = str(uuid.uuid4())
    seq_id = str(uuid.uuid4())
    scene_data = {
        "scene_id": sid,
        "sequence_id": seq_id,
        "project_id": scene.vsdl_document.get("project_id", ""),
        "title": scene.title,
        "duration_frames": scene.duration_frames,
        "frame_rate": scene.frame_rate,
        "canvas_width": scene.canvas_width,
        "canvas_height": scene.canvas_height,
        "background_color": scene.background_color,
        "status": "draft",
        "vsdl_document": scene.vsdl_document,
        "vsdl_version": "1.0.0",
        "validation_errors": [],
        "created_at": datetime.utcnow().isoformat(),
        "updated_at": datetime.utcnow().isoformat(),
    }
    scenes[sid] = scene_data
    return SceneResponse(
        scene_id=sid,
        sequence_id=seq_id,
        title=scene.title,
        status="draft",
        vsdl_version="1.0.0",
    )


@app.get("/api/v1/scenes/{scene_id}", response_model=SceneResponse)
async def get_scene(scene_id: str):
    if scene_id not in scenes:
        raise HTTPException(status_code=404, detail="Scene not found")
    s = scenes[scene_id]
    return SceneResponse(
        scene_id=s["scene_id"],
        sequence_id=s["sequence_id"],
        title=s["title"],
        status=s["status"],
        vsdl_version=s["vsdl_version"],
    )


@app.post("/api/v1/scenes/{scene_id}/validate")
async def validate_scene(scene_id: str, vsdl_document: dict):
    if scene_id not in scenes:
        raise HTTPException(status_code=404, detail="Scene not found")
    return {"valid": True, "errors": []}


# ---------------------------------------------------------------------------
# Assets
# ---------------------------------------------------------------------------

@app.get("/api/v1/projects/{project_id}/assets/")
async def list_assets(project_id: str):
    return [a for a in assets.values() if a.get("project_id") == project_id]


@app.post("/api/v1/assets/", response_model=AssetResponse, status_code=201)
async def create_asset(asset: AssetCreate):
    aid = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()
    asset_data = {
        "asset_id": aid,
        "project_id": asset.project_id if hasattr(asset, "project_id") else "",
        "type": asset.type,
        "name": asset.name,
        "description": asset.description,
        "status": "active",
        "created_at": now,
        "updated_at": now,
    }
    assets[aid] = asset_data
    return AssetResponse(
        asset_id=aid,
        project_id=asset_data["project_id"],
        type=asset.type,
        name=asset.name,
        status="active",
    )


@app.get("/api/v1/assets/{asset_id}", response_model=AssetResponse)
async def get_asset(asset_id: str):
    if asset_id not in assets:
        raise HTTPException(status_code=404, detail="Asset not found")
    a = assets[asset_id]
    return AssetResponse(
        asset_id=a["asset_id"],
        project_id=a["project_id"],
        type=a["type"],
        name=a["name"],
        status=a["status"],
    )


# ---------------------------------------------------------------------------
# Shots
# ---------------------------------------------------------------------------

@app.post("/api/v1/scenes/{scene_id}/shots/", response_model=ShotResponse, status_code=201)
async def create_shot(scene_id: str, shot: ShotCreate):
    if scene_id not in scenes:
        raise HTTPException(status_code=404, detail="Scene not found")
    sid = str(uuid.uuid4())
    return ShotResponse(
        shot_id=sid,
        scene_id=scene_id,
        shot_index=shot.shot_index,
        start_frame=shot.start_frame,
        end_frame=shot.end_frame,
    )


@app.patch("/api/v1/shots/{shot_id}", response_model=ShotResponse)
async def update_shot(shot_id: str, updates: dict):
    return ShotResponse(
        shot_id=shot_id,
        scene_id="",
        shot_index=0,
        start_frame=0,
        end_frame=0,
    )


@app.delete("/api/v1/shots/{shot_id}", status_code=204)
async def delete_shot(shot_id: str):
    return


# ---------------------------------------------------------------------------
# Render Jobs
# ---------------------------------------------------------------------------

@app.post("/api/v1/render-jobs/{scene_id}", response_model=RenderResponse, status_code=202)
async def queue_render(scene_id: str, request: RenderRequest):
    jid = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()
    render_jobs[jid] = {
        "job_id": jid,
        "project_id": "",
        "scene_id": scene_id,
        "renderer_id": request.renderer_id,
        "profile_name": request.profile_name,
        "status": "queued",
        "priority": request.priority,
        "input_hash": str(uuid.uuid4()),
        "output_uri": None,
        "frames_total": None,
        "frames_completed": 0,
        "error_message": None,
        "error_code": None,
        "started_at": None,
        "completed_at": None,
        "celery_task_id": None,
        "created_at": now,
        "updated_at": now,
    }
    return RenderResponse(
        job_id=jid,
        status="queued",
        input_hash=render_jobs[jid]["input_hash"],
        cached=False,
    )


@app.get("/api/v1/render-jobs/")
async def list_render_jobs():
    return list(render_jobs.values())


@app.get("/api/v1/render-jobs/{job_id}")
async def get_render_job(job_id: str):
    if job_id not in render_jobs:
        raise HTTPException(status_code=404, detail="Render job not found")
    return render_jobs[job_id]


@app.post("/api/v1/render-jobs/{job_id}/cancel")
async def cancel_render(job_id: str):
    if job_id in render_jobs:
        render_jobs[job_id]["status"] = "cancelled"
    return


# ---------------------------------------------------------------------------
# Approvals
# ---------------------------------------------------------------------------

@app.get("/api/v1/projects/{project_id}/approvals/")
async def list_approvals(project_id: str):
    return [a for a in approvals.values() if a.get("project_id") == project_id]


@app.post("/api/v1/approvals/", status_code=201)
async def create_approval(data: dict):
    aid = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()
    approvals[aid] = {
        "approval_id": aid,
        "project_id": data.get("project_id", ""),
        "object_type": data.get("object_type", ""),
        "object_id": data.get("object_id", ""),
        "object_version": data.get("object_version"),
        "decision": "pending",
        "requested_by": data.get("requested_by", ""),
        "decided_by": None,
        "comments": data.get("comments"),
        "requested_at": now,
        "decided_at": None,
    }
    return approvals[aid]


@app.post("/api/v1/approvals/{approval_id}/decide")
async def decide_approval(approval_id: str, data: dict):
    if approval_id not in approvals:
        raise HTTPException(status_code=404, detail="Approval not found")
    approvals[approval_id]["decision"] = data.get("decision", "pending")
    approvals[approval_id]["comments"] = data.get("comments")
    approvals[approval_id]["decided_at"] = datetime.utcnow().isoformat()
    return approvals[approval_id]


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    port = int(os.environ.get("PVSE_API_PORT", "8000"))
    uvicorn.run(app, host="127.0.0.1", port=port)
