"""Database/session abstraction for PVSE storage layer.

Phase 0: In-memory storage implementation (no SQLAlchemy dependency).
Phase 1+: Replace with SQLAlchemy async engine + PostgreSQL.
"""

from typing import Any, AsyncIterator, Dict, List, Optional
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import uuid


def generate_uuid() -> str:
    return str(uuid.uuid4())


# Entity-specific primary key fields used by repositories and services.
_ENTITY_ID_FIELDS: Dict[str, str] = {
    "projects": "project_id",
    "sequences": "sequence_id",
    "scenes": "scene_id",
    "shots": "shot_id",
    "assets": "asset_id",
    "asset_versions": "version_id",
    "asset_files": "file_id",
    "asset_dependencies": "dependency_id",
    "render_jobs": "job_id",
    "approvals": "approval_id",
    "approval_requests": "request_id",
    "project_events": "event_id",
    "visual_bibles": "bible_id",
    "scene_visual_plans": "plan_id",
    "storyboard_plans": "plan_id",
}


class InMemoryStore:
    """Thread-unsafe in-memory data store for Phase 0 development.

    Provides dictionary-based storage keyed by entity type and ID.
    """

    def __init__(self) -> None:
        self._tables: Dict[str, Dict[str, dict[str, Any]]] = {}

    def _table(self, name: str) -> Dict[str, dict[str, Any]]:
        if name not in self._tables:
            self._tables[name] = {}
        return self._tables[name]

    def create(self, table: str, record: dict[str, Any]) -> dict[str, Any]:
        entity_field = _ENTITY_ID_FIELDS.get(table)
        record_id = record.get("id")
        if not record_id and entity_field:
            record_id = record.get(entity_field)
        record_id = record_id or generate_uuid()
        record["id"] = record_id
        if entity_field:
            record[entity_field] = record_id
        record["created_at"] = datetime.now(timezone.utc).isoformat()
        record["updated_at"] = record["created_at"]
        self._table(table)[record_id] = record
        return record

    def get(self, table: str, record_id: str) -> Optional[dict[str, Any]]:
        return self._table(table).get(record_id)

    def list(self, table: str, filters: Optional[dict[str, Any]] = None) -> List[dict[str, Any]]:
        records = list(self._table(table).values())
        if filters:
            filtered = []
            for r in records:
                match = all(r.get(k) == v for k, v in filters.items())
                if match:
                    filtered.append(r)
            records = filtered
        return records

    def update(self, table: str, record_id: str, updates: dict[str, Any]) -> Optional[dict[str, Any]]:
        record = self.get(table, record_id)
        if not record:
            return None
        record.update(updates)
        record["updated_at"] = datetime.now(timezone.utc).isoformat()
        self._table(table)[record_id] = record
        return record

    def delete(self, table: str, record_id: str) -> bool:
        if record_id in self._table(table):
            del self._table(table)[record_id]
            return True
        return False

    def query(self, table: str, **filters: Any) -> List[dict[str, Any]]:
        """Query records matching all filter criteria."""
        return self.list(table, filters)


# Global store instance
_store = InMemoryStore()


@asynccontextmanager
async def get_session() -> AsyncIterator[InMemoryStore]:
    """Async context manager providing access to the in-memory store.

    Yields a store-like object with create/get/list/update/delete/query methods.
    """
    yield _store


async def init_db() -> None:
    """Initialize the database (no-op for in-memory store)."""
    pass


async def close_db() -> None:
    """Close database connections (no-op for in-memory store)."""
    pass


__all__ = ["get_session", "init_db", "close_db", "generate_uuid", "InMemoryStore"]
