"""Asset file repository - CRUD operations for asset files using in-memory store."""

from typing import Any, Dict, List, Optional
from uuid import UUID

from pvse.storage.db import _store


class AssetFileRepository:
    """Repository for asset file CRUD operations using in-memory store."""

    TABLE = "asset_files"

    async def create(self, file_data: Dict[str, Any]) -> dict[str, Any]:
        """Create a new asset file record."""
        return _store.create(self.TABLE, file_data)

    async def list_by_version(
        self,
        version_id: UUID,
        role_filter: Optional[str] = None,
    ) -> List[dict[str, Any]]:
        """List files for an asset version."""
        records = _store.list(self.TABLE)
        filtered = [
            r for r in records
            if r.get("version_id") == str(version_id)
            and (role_filter is None or r.get("role") == role_filter)
        ]
        return filtered

    async def get_by_role(
        self,
        version_id: UUID,
        role: str,
    ) -> Optional[dict[str, Any]]:
        """Get a file by version and role."""
        records = _store.list(self.TABLE)
        for r in records:
            if r.get("version_id") == str(version_id) and r.get("role") == role:
                return r
        return None

    async def delete_by_version(self, version_id: UUID) -> int:
        """Delete all files for a version. Returns count deleted."""
        records = _store.list(self.TABLE)
        count = 0
        for r in records:
            if r.get("version_id") == str(version_id):
                _store.delete(self.TABLE, r["id"])
                count += 1
        return count


__all__ = ["AssetFileRepository"]