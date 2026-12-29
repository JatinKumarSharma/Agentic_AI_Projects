"""Asset service - business logic for asset management."""

from typing import Any, Dict, List, Optional
from uuid import UUID

from pvse.domain.registry.asset_registry import AssetRegistry
from pvse.domain.registry.version_controller import VersionController
from pvse.storage.repositories.asset_repository import AssetRepository
from pvse.storage.repositories.asset_version_repository import AssetVersionRepository


class AssetService:
    """Service layer for asset operations."""

    def __init__(
        self,
        asset_repository: AssetRepository,
        version_repository: AssetVersionRepository,
    ):
        self._assets = asset_repository
        self._versions = version_repository
        self._registry = AssetRegistry(asset_repository, version_repository)
        self._version_controller = VersionController(version_repository)

    async def create_asset(
        self,
        project_id: UUID,
        asset_type: str,
        name: str,
        description: Optional[str] = None,
    ) -> dict[str, Any]:
        """Create a new asset."""
        asset = await self._registry.create_asset(
            project_id=str(project_id),
            asset_type=asset_type,
            name=name,
            description=description,
        )
        return {
            "asset_id": asset.asset_id,
            "project_id": asset.project_id,
            "type": asset.type,
            "name": asset.name,
            "status": asset.status,
        }

    async def get_asset(self, asset_id: UUID) -> Optional[dict[str, Any]]:
        """Get an asset with all versions."""
        asset = await self._assets.get_by_id(str(asset_id))
        if not asset:
            return None
        versions = await self._versions.list_by_asset(str(asset_id))
        return {
            "asset_id": str(asset["asset_id"]),
            "project_id": str(asset["project_id"]),
            "type": asset["type"],
            "name": asset["name"],
            "status": asset["status"],
            "versions": versions,
        }

    async def create_asset_version(
        self,
        asset_id: UUID,
        version: str,
        metadata: dict[str, Any],
        files: List[dict[str, Any]],
    ) -> dict[str, Any]:
        """Create a new asset version."""
        version_info = await self._registry.create_version(
            asset_id=str(asset_id),
            version=version,
            metadata=metadata,
            files=files,
        )
        return {
            "version_id": version_info.version_id,
            "asset_id": version_info.asset_id,
            "version": version_info.version,
            "status": version_info.status,
        }

    async def approve_asset_version(
        self,
        version_id: UUID,
        approved_by: UUID,
    ) -> dict[str, Any]:
        """Approve an asset version."""
        version_info = await self._registry.approve_version(
            version_id=str(version_id),
            approved_by=str(approved_by),
        )
        return {
            "version_id": version_info.version_id,
            "version": version_info.version,
            "status": version_info.status,
            "approved_by": version_info.approved_by,
        }

    async def list_assets(
        self,
        project_id: UUID,
        type_filter: Optional[str] = None,
    ) -> List[dict[str, Any]]:
        """List assets by project."""
        assets = await self._assets.list_by_project(str(project_id), type_filter)
        return [
            {
                "asset_id": str(a["asset_id"]),
                "type": a["type"],
                "name": a["name"],
                "status": a["status"],
            }
            for a in assets
        ]


__all__ = ["AssetService"]