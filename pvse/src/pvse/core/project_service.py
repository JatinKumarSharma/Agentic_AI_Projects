"""Project service - business logic for project management."""

from typing import Any, Dict, List, Optional
from uuid import UUID

from pvse.storage.repositories.project_repository import ProjectRepository


class ProjectService:
    """Service layer for project operations."""

    def __init__(self, project_repository: ProjectRepository):
        self._repo = project_repository

    async def create_project(
        self,
        name: str,
        slug: str,
        owner_id: UUID,
        description: Optional[str] = None,
        settings: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Create a new project."""
        existing = await self._repo.get_by_slug(slug)
        if existing:
            raise ValueError(f"Project with slug '{slug}' already exists")

        project = await self._repo.create({
            "name": name,
            "slug": slug,
            "owner_id": str(owner_id),
            "description": description or "",
            "settings": settings or {},
            "status": "active",
        })

        return {
            "project_id": str(project["project_id"]),
            "name": project["name"],
            "slug": project["slug"],
            "description": project.get("description", ""),
            "owner_id": str(project["owner_id"]),
            "status": project["status"],
            "settings": project.get("settings", {}),
            "created_at": project["created_at"],
            "updated_at": project["updated_at"],
        }

    async def get_project(self, project_id: UUID) -> Optional[dict[str, Any]]:
        """Get a project by ID."""
        project = await self._repo.get_by_id(project_id)
        if not project:
            return None
        return {
            "project_id": str(project["project_id"]),
            "name": project["name"],
            "slug": project["slug"],
            "description": project.get("description", ""),
            "owner_id": str(project["owner_id"]),
            "status": project["status"],
            "settings": project.get("settings", {}),
            "created_at": project["created_at"],
            "updated_at": project["updated_at"],
        }

    async def update_project(
        self,
        project_id: UUID,
        updates: Dict[str, Any],
    ) -> Optional[dict[str, Any]]:
        """Update project settings."""
        project = await self._repo.update(project_id, updates)
        if not project:
            return None
        return {
            "project_id": str(project["project_id"]),
            "status": project["status"],
            "updated_at": project["updated_at"],
        }

    async def archive_project(self, project_id: UUID) -> bool:
        """Archive a project (soft delete)."""
        return await self._repo.archive(project_id)

    async def list_projects(
        self,
        owner_id: UUID,
        status: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> List[dict[str, Any]]:
        """List projects by owner."""
        projects = await self._repo.list_by_owner(owner_id, status, limit, offset)
        return [
            {
                "project_id": str(p["project_id"]),
                "name": p["name"],
                "slug": p["slug"],
                "status": p["status"],
                "created_at": p["created_at"],
            }
            for p in projects
        ]


__all__ = ["ProjectService"]