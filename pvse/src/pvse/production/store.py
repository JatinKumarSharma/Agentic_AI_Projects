"""SQLite persistence for productions (local single-user engine)."""

from __future__ import annotations

import json
import sqlite3
from typing import Any
import threading
from datetime import datetime, timezone
from pathlib import Path

_JSON_FIELDS = {"script_json", "scenes_json", "vsdl_json"}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS productions (
    id TEXT PRIMARY KEY,
    title TEXT,
    idea TEXT NOT NULL,
    duration_seconds INTEGER NOT NULL,
    aspect TEXT NOT NULL,
    style TEXT NOT NULL,
    status TEXT NOT NULL,
    stage TEXT NOT NULL,
    progress INTEGER NOT NULL DEFAULT 0,
    error TEXT,
    provider TEXT,
    script_json TEXT,
    scenes_json TEXT,
    vsdl_json TEXT,
    video_rel TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
)
"""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ProductionStore:
    def __init__(self, db_path: Path):
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.execute(_SCHEMA)
            self._conn.commit()

    def create(self, record: dict[str, Any]) -> dict[str, Any]:
        columns = [
            "id", "title", "idea", "duration_seconds", "aspect", "style", "status",
            "stage", "progress", "error", "provider", "script_json", "scenes_json",
            "vsdl_json", "video_rel", "created_at", "updated_at",
        ]
        values = []
        for column in columns:
            value = record.get(column)
            if column in _JSON_FIELDS and value is not None:
                value = json.dumps(value)
            values.append(value)
        placeholders = ", ".join("?" for _ in columns)
        with self._lock:
            self._conn.execute(
                f"INSERT INTO productions ({', '.join(columns)}) VALUES ({placeholders})",
                values,
            )
            self._conn.commit()
        return self.get(record["id"])  # type: ignore[return-value]

    def update(self, production_id: str, **fields: Any) -> dict[str, Any] | None:
        if not fields:
            return self.get(production_id)
        fields["updated_at"] = utc_now()
        assignments = []
        values = []
        for key, value in fields.items():
            if key in _JSON_FIELDS and value is not None:
                value = json.dumps(value)
            assignments.append(f"{key} = ?")
            values.append(value)
        values.append(production_id)
        with self._lock:
            self._conn.execute(
                f"UPDATE productions SET {', '.join(assignments)} WHERE id = ?", values
            )
            self._conn.commit()
        return self.get(production_id)

    def get(self, production_id: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM productions WHERE id = ?", (production_id,)
            ).fetchone()
        return self._decode(row) if row else None

    def list(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM productions ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [self._decode(row) for row in rows]

    def recover_interrupted(self) -> int:
        with self._lock:
            cursor = self._conn.execute(
                "UPDATE productions SET status = 'failed', error = ?, updated_at = ? "
                "WHERE status IN ('queued', 'running')",
                ("Engine restarted before this production finished", utc_now()),
            )
            self._conn.commit()
        return cursor.rowcount

    @staticmethod
    def _decode(row: sqlite3.Row) -> dict[str, Any]:
        record = dict(row)
        for field in _JSON_FIELDS:
            if record.get(field):
                try:
                    record[field] = json.loads(record[field])
                except json.JSONDecodeError:
                    record[field] = None
        return record

    def delete(self, production_id: str) -> bool:
        with self._lock:
            cursor = self._conn.execute("DELETE FROM productions WHERE id = ?", (production_id,))
            self._conn.commit()
        return cursor.rowcount > 0

    def close(self) -> None:
        with self._lock:
            self._conn.close()
