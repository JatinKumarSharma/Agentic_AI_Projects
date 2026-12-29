"""Asset repository - CRUD operations for assets using in-memory store."""

from typing import Any, Dict, List, Optional
from pvse.storage.db import _store


class AssetRepository:
    """Repository for asset CRUD operations using in-memory store."""

    TABLE = "assets"

    async def create(self, asset_data: Dict[str, Any]) -> dict[str, Any]:
        """Create a new asset."""
        return _store.create(self.TABLE, asset_data)

    async def get_by_id(self, asset_id: str) -> Optional[dict[str, Any]]:
        """Get an asset by ID."""
        return _store.get(self.TABLE, str(asset_id))

    async def list_by_project(
        self,
        project_id: str,
        type_filter: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> List[dict[str, Any]]:
        """List assets by project with optional type filter."""
        records = _store.list(self.TABLE)
        filtered = [
            r for r in records
            if r.get("project_id") == str(project_id)
            and (type_filter is None or r.get("type") == type_filter)
        ]
        return filtered[offset:offset + limit]

    async def get_current_version(self, asset_id: str) -> Optional[dict[str, Any]]:
        """Get the current version of an asset."""
        asset = await self.get_by_id(asset_id)
        if not asset or not asset.get("current_version_id"):
            return None
        from pvse.storage.repositories.asset_version_repository import AssetVersionRepository
        ver_repo = AssetVersionRepository()
        return await ver_repo.get_by_id(asset["current_version_id"])

    async def update_status(self, asset_id: str, status: str) -> Optional[dict[str, Any]]:
        """Update asset status."""
        return _store.update(self.TABLE, str(asset_id), {"status": status})

    async def add_file(
        self,
        version_id: str,
        storage_uri: str,
        mime_type: str,
        size_bytes: int,
        checksum_sha256: str,
        role: str,
    ) -> dict[str, Any]:
        """Add a file reference to an asset version."""
        return _store.create("asset_files", {
            "version_id": str(version_id),
            "storage_uri": storage_uri,
            "mime_type": mime_type,
            "size_bytes": size_bytes,
            "checksum_sha256": checksum_sha256,
            "role": role,
        })

    async def list_files_by_version(
        self,
        version_id: str,
        role_filter: Optional[str] = None,
    ) -> List[dict[str, Any]]:
        """List files for an asset version."""
        records = _store.list("asset_files")
        filtered = [
            r for r in records
            if r.get("version_id") == str(version_id)
            and (role_filter is None or r.get("role") == role_filter)
        ]
        return filtered

    async def get_file_by_role(
        self,
        version_id: str,
        role: str,
    ) -> Optional[dict[str, Any]]:
        """Get a file by version and role."""
        records = _store.list("asset_files")
        for r in records:
            if r.get("version_id") == str(version_id) and r.get("role") == role:
                return r
        return None

    async def get_dependency_closure(self, version_id: str) -> List[str]:
        """Get transitive closure of dependent versions."""
        return []

    async def find_scenes_using_version(self, version_id: str) -> List[str]:
        """Find scene IDs that reference a specific asset version."""
        return []


__all__ = ["AssetRepository"]