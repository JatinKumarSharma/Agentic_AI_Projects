"""Asset registry - manages asset identity, versions, and file references.

Provides CRUD operations for assets and their immutable versions.
"""

import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from pvse.storage.repositories.asset_repository import AssetRepository
from pvse.storage.repositories.asset_version_repository import AssetVersionRepository


@dataclass(frozen=True)
class AssetVersionInfo:
    """Immutable asset version information."""

    version_id: str
    asset_id: str
    version: str
    status: str
    metadata: Dict[str, Any]
    approved_by: Optional[str]
    approved_at: Optional[datetime]
    created_at: datetime


@dataclass(frozen=True)
class AssetInfo:
    """Asset identity information."""

    asset_id: str
    project_id: str
    type: str
    name: str
    status: str
    current_version_id: Optional[str]
    created_at: datetime


class AssetRegistry:
    """Manages assets and their versions with immutability guarantees."""

    def __init__(
        self,
        asset_repository: AssetRepository,
        version_repository: AssetVersionRepository,
    ):
        self._assets = asset_repository
        self._versions = version_repository

    async def create_asset(
        self,
        project_id: str,
        asset_type: str,
        name: str,
        description: Optional[str] = None,
    ) -> AssetInfo:
        """Create a new asset with immutable identity."""
        asset_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)

        await self._assets.create(
            {
                "asset_id": asset_id,
                "project_id": project_id,
                "type": asset_type,
                "name": name,
                "description": description or "",
                "status": "active",
                "created_at": now,
            }
        )

        return AssetInfo(
            asset_id=asset_id,
            project_id=project_id,
            type=asset_type,
            name=name,
            status="active",
            current_version_id=None,
            created_at=now,
        )

    async def create_version(
        self,
        asset_id: str,
        version: str,
        metadata: Dict[str, Any],
        files: List[Dict[str, Any]],
    ) -> AssetVersionInfo:
        """Create a new immutable asset version."""
        now = datetime.now(timezone.utc)
        version_id = str(uuid.uuid4())

        # Validate semver format
        if not re.match(r"^v\d+\.\d+\.\d+$", version):
            raise ValueError(f"Invalid version format: {version}. Expected vMAJOR.MINOR.PATCH")

        await self._versions.create(
            {
                "version_id": version_id,
                "asset_id": asset_id,
                "version": version,
                "status": "draft",
                "metadata": metadata,
                "created_at": now,
            }
        )

        # Store file references
        for file_info in files:
            await self._assets.add_file(
                version_id=version_id,
                storage_uri=file_info["storage_uri"],
                mime_type=file_info["mime_type"],
                size_bytes=file_info["size_bytes"],
                checksum_sha256=file_info["checksum_sha256"],
                role=file_info["role"],
            )

        return AssetVersionInfo(
            version_id=version_id,
            asset_id=asset_id,
            version=version,
            status="draft",
            metadata=metadata,
            approved_by=None,
            approved_at=None,
            created_at=now,
        )

    async def get_asset_version(self, asset_id: str, version: str) -> Dict[str, Any]:
        """Get asset version by ID and version string. Raises KeyError if not found."""
        return await self._versions.get_by_asset_and_version(asset_id, version)

    async def approve_version(self, version_id: str, approved_by: str) -> AssetVersionInfo:
        """Approve an asset version. Only draft/review versions can be approved."""
        version = await self._versions.get_by_id(version_id)
        if version is None:
            raise KeyError(f"Version {version_id} not found")
        if version["status"] == "approved":
            raise ValueError(f"Version {version_id} is already approved")

        await self._versions.approve(version_id, approved_by)
        updated = await self._versions.get_by_id(version_id)
        if updated is None:
            raise KeyError(f"Version {version_id} disappeared during approval")

        approved_at = updated.get("approved_at")
        if isinstance(approved_at, str):
            approved_at = datetime.fromisoformat(approved_at)
        elif not isinstance(approved_at, datetime):
            approved_at = None
        return AssetVersionInfo(
            version_id=updated["version_id"],
            asset_id=updated["asset_id"],
            version=updated["version"],
            status=updated["status"],
            metadata=updated["metadata"],
            approved_by=updated.get("approved_by"),
            approved_at=approved_at,
            created_at=updated["created_at"],
        )

    async def get_dependency_closure(self, version_id: str) -> List[str]:
        """Get all transitive dependent asset version IDs."""
        return await self._assets.get_dependency_closure(version_id)

    async def invalidate_dependents(self, version_id: str) -> List[str]:
        """Find scenes that reference this asset version and need re-rendering."""
        return await self._assets.find_scenes_using_version(version_id)


__all__ = ["AssetRegistry", "AssetInfo", "AssetVersionInfo"]
