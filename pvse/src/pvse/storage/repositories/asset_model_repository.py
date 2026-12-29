"""Asset Model repository - CRUD operations for Assets (Phase 1 model)."""

from typing import Any, Dict, List, Optional
from uuid import UUID

from pvse.storage.db import _store


class AssetModelRepository:
    """Repository for Asset Model CRUD operations."""

    TABLE = "assets"

    async def create(self, asset_data: Dict[str, Any]) -> dict[str, Any]:
        """Create a new asset."""
        return _store.create(self.TABLE, asset_data)

    async def get_by_id(self, asset_id: UUID) -> Optional[dict[str, Any]]:
        """Get an asset by ID."""
        return _store.get(self.TABLE, str(asset_id))

    async def get_by_name(self, project_id: UUID, name: str, type_filter: Optional[str] = None) -> Optional[dict[str, Any]]:
        """Get an asset by name (and optional type)."""
        records = _store.list(self.TABLE)
        for record in records:
            if (record.get("project_id") == str(project_id) and
                record.get("name") == name.lower().replace(" ", "_") and
                (type_filter is None or record.get("type") == type_filter)):
                return record
        return None

    async def list_by_project(
        self,
        project_id: UUID,
        type_filter: Optional[str] = None,
        status_filter: Optional[str] = None,
    ) -> List[dict[str, Any]]:
        """List assets by project with optional filters."""
        records = _store.list(self.TABLE)
        filtered = [
            r for r in records
            if r.get("project_id") == str(project_id)
            and (type_filter is None or r.get("type") == type_filter)
            and (status_filter is None or r.get("status") == status_filter)
        ]
        return filtered

    async def update(self, asset_id: UUID, updates: Dict[str, Any]) -> Optional[dict[str, Any]]:
        """Update asset fields."""
        return _store.update(self.TABLE, str(asset_id), updates)

    async def update_status(self, asset_id: UUID, status: str) -> Optional[dict[str, Any]]:
        """Update asset status."""
        return _store.update(self.TABLE, str(asset_id), {"status": status})

    async def approve(self, asset_id: UUID, approved_by: UUID, notes: str = "") -> Optional[dict[str, Any]]:
        """Approve an asset."""
        from datetime import datetime
        return _store.update(self.TABLE, str(asset_id), {
            "status": "approved",
            "approved_by": str(approved_by),
            "approved_at": datetime.now().isoformat(),
            "approval_notes": notes,
        })

    async def create_version(
        self,
        base_asset_id: UUID,
        version: str,
        changes: Dict[str, Any],
    ) -> dict[str, Any]:
        """Create a new version of an asset."""
        base = await self.get_by_id(base_asset_id)
        if not base:
            raise ValueError(f"Asset {base_asset_id} not found")
        
        new_asset = base.copy()
        new_asset.pop("id", None)
        new_asset["asset_id"] = __import__("uuid").uuid4().__str__()
        new_asset["current_version"] = version
        new_asset["status"] = "draft"
        new_asset["approved_by"] = None
        new_asset["approved_at"] = None
        new_asset["approval_notes"] = ""
        new_asset["created_at"] = __import__("datetime").datetime.now().isoformat()
        new_asset["updated_at"] = new_asset["created_at"]
        
        # Apply changes
        for key, value in changes.items():
            if key in new_asset:
                new_asset[key] = value
        
        return _store.create(self.TABLE, new_asset)

    async def get_approved_versions(self, project_id: UUID, asset_name: str) -> List[dict[str, Any]]:
        """Get all approved versions of an asset by name."""
        records = _store.list(self.TABLE)
        return [
            r for r in records
            if r.get("project_id") == str(project_id)
            and r.get("name") == asset_name
            and r.get("status") == "approved"
        ]


__all__ = ["AssetModelRepository"]