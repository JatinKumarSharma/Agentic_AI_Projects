"""Auto-generated async client for PVSE API."""

import asyncio
from typing import Any, Dict, List, Optional
from uuid import UUID
import httpx
from pydantic import BaseModel

from pvse.generated.models import *

class PVSEClient:
    """Async client for PVSE API."""
    
    def __init__(self, base_url: str = "http://localhost:8000", api_key: str = ""):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            headers={"Authorization": f"Bearer {api_key}"} if api_key else {},
            timeout=30.0,
        )
    
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, *args):
        await self._client.aclose()
    
    # Projects
    async def create_project(self, name: str, slug: str, description: str = "") -> Project:
        response = await self._client.post("/api/v1/projects", json={
            "name": name,
            "slug": slug,
            "description": description,
        })
        return Project(**response.json())
    
    async def get_project(self, project_id: UUID) -> Project:
        response = await self._client.get(f"/api/v1/projects/{project_id}")
        return Project(**response.json())
    
    async def list_projects(self, skip: int = 0, limit: int = 100) -> List[Project]:
        response = await self._client.get("/api/v1/projects", params={"skip": skip, "limit": limit})
        return [Project(**p) for p in response.json()]
    
    # Scenes
    async def create_scene(self, project_id: UUID, scene_data: Dict) -> Scene:
        response = await self._client.post(f"/api/v1/projects/{project_id}/scenes", json=scene_data)
        return Scene(**response.json())
    
    async def get_scene(self, scene_id: UUID) -> Scene:
        response = await self._client.get(f"/api/v1/scenes/{scene_id}")
        return Scene(**response.json())
    
    # Render Jobs
    async def submit_render(self, job: RenderJobRequest) -> RenderJob:
        response = await self._client.post("/api/v1/render-jobs", json=job.dict())
        return RenderJob(**response.json())
    
    async def get_render_status(self, job_id: UUID) -> RenderJob:
        response = await self._client.get(f"/api/v1/render-jobs/{job_id}")
        return RenderJob(**response.json())
    
    async def wait_for_render(self, job_id: UUID, timeout: float = 3600) -> RenderJob:
        """Wait for render to complete."""
        while True:
            job = await self.get_render_status(job_id)
            if job.status in ("completed", "failed", "cancelled"):
                return job
            await asyncio.sleep(5)
    
    # Assets
    async def upload_asset(self, project_id: UUID, file_path: str, asset_type: str) -> Asset:
        with open(file_path, "rb") as f:
            files = {"file": (Path(file_path).name, f, "application/octet-stream")}
            response = await self._client.post(
                f"/api/v1/projects/{project_id}/assets",
                data={"asset_type": asset_type},
                files=files,
            )
        return Asset(**response.json())
    
    async def close(self):
        await self._client.aclose()
