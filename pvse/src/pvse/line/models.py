"""Typed models for runs, stations, issues and revisions."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


StationState = Literal["pending", "running", "passed", "needs_review", "failed", "superseded"]
RunStatus = Literal["queued", "running", "awaiting_user", "paused", "done", "failed"]
Source = Literal["model", "fallback", "deterministic"]


class Issue(BaseModel):
    code: str
    severity: Literal["error", "warn"] = "error"
    field: str | None = None
    message: str
    hint: str | None = None


class StationRecord(BaseModel):
    id: str
    index: int
    title: str = ""
    version: str = "1"
    kind: Literal["deterministic", "assisted"] = "deterministic"
    checkpoint: bool = False
    state: StationState = "pending"
    source: Source | None = None
    task: str | None = None
    model: str | None = None
    attempts: int = 0
    fallback_reason: str | None = None
    issues: list[Issue] = Field(default_factory=list)
    error: str | None = None
    decision_token: str | None = None
    input_hash: str | None = None
    cache_key: str | None = None
    previews: list[str] = Field(default_factory=list)
    artifact_rel: str | None = None
    colony: dict[str, Any] | None = None
    note: str | None = None
    edits: dict[str, Any] = Field(default_factory=dict)
    updated_at: str = Field(default_factory=utc_now)


class RunRecord(BaseModel):
    id: str
    line: str
    title: str = ""
    status: RunStatus = "queued"
    brief: dict[str, Any] = Field(default_factory=dict)
    answers: dict[str, Any] = Field(default_factory=dict)
    authenticated: bool = False
    current: str | None = None
    stations: list[StationRecord] = Field(default_factory=list)
    revision_count: int = 0
    error: str | None = None
    created_at: str = Field(default_factory=utc_now)
    updated_at: str = Field(default_factory=utc_now)


class Revision(BaseModel):
    number: int
    station: str
    action: Literal["change", "retry", "regenerate"]
    note: str | None = None
    edits: dict[str, Any] = Field(default_factory=dict)
    created_at: str = Field(default_factory=utc_now)
