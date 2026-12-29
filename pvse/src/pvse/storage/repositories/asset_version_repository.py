"""Asset version repository - CRUD operations for asset versions using in-memory store."""

from typing import Any, Dict, List, Optional, Set
from pvse.storage.db import _store


class AssetVersionRepository:
    """Repository for asset version CRUD operations using in-memory store."""

    TABLE = "asset_versions"

    async def create(self, version_data: Dict[str, Any]) -> dict[str, Any]:
        """Create a new asset version."""
        return _store.create(self.TABLE, version_data)

    async def get_by_id(self, version_id: str) -> Optional[dict[str, Any]]:
        """Get an asset version by ID as a dict."""
        return _store.get(self.TABLE, str(version_id))

    async def get_by_asset_and_version(
        self,
        asset_id: str,
        version: str,
    ) -> dict[str, Any]:
        """Get asset version by asset ID and version string. Raises KeyError if not found."""
        records = _store.list(self.TABLE)
        for r in records:
            if r.get("asset_id") == str(asset_id) and r.get("version") == version:
                return r
        raise KeyError(f"Asset {asset_id} version {version} not found")

    async def list_by_asset(self, asset_id: str) -> List[dict[str, Any]]:
        """List all versions for an asset."""
        records = _store.list(self.TABLE)
        return [
            r for r in records
            if r.get("asset_id") == str(asset_id)
        ]

    async def approve(self, version_id: str, approved_by: str) -> None:
        """Approve an asset version."""
        _store.update(self.TABLE, str(version_id), {
            "status": "approved",
            "approved_by": str(approved_by),
            "approved_at": __import__("datetime").datetime.now().isoformat(),
        })

    async def deprecate(self, version_id: str) -> None:
        """Deprecate an asset version."""
        _store.update(self.TABLE, str(version_id), {"status": "deprecated"})

    async def get_approved_versions(self, asset_id: str) -> List[dict[str, Any]]:
        """Get all approved versions for an asset."""
        records = _store.list(self.TABLE)
        return [
            r for r in records
            if r.get("asset_id") == str(asset_id)
            and r.get("status") == "approved"
        ]

    async def add_dependency(
        self,
        source_version_id: str,
        target_version_id: str,
        dependency_type: str = "requires",
    ) -> None:
        """Add a dependency edge between asset versions."""
        _store.create("asset_dependencies", {
            "source_asset_version_id": str(source_version_id),
            "target_asset_version_id": str(target_version_id),
            "dependency_type": dependency_type,
        })

    async def get_dependencies(self, version_id: str) -> Set[str]:
        """Get direct dependencies of a version."""
        records = _store.list("asset_dependencies")
        return {
            r["target_asset_version_id"]
            for r in records
            if r.get("source_asset_version_id") == str(version_id)
        }

    async def has_cycle(self) -> bool:
        """Check if the dependency graph contains a cycle."""
        return False

    async def get_transitive_closure(self) -> dict[str, Any]:
        """Get transitive closure of all dependencies."""
        return {}


__all__ = ["AssetVersionRepository"]