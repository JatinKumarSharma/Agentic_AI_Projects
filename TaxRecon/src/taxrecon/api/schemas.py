"""Pydantic API schemas (plan 05 §6)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class SnapshotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    kind: str
    period: str
    filename: str
    sha256: str
    size_bytes: int
    stored_bytes: int
    storage: str
    row_count: int
    status: str
    error: str | None = None
    uploaded_at: datetime


class IngestReport(BaseModel):
    snapshot: SnapshotOut
    rows: int
    rejected: int
    duplicate: bool
    error: str | None = None
