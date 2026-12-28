"""Snapshot upload, list and template endpoints (plan 05 §6.1, P1-02/P1-04)."""

from __future__ import annotations

import re
from typing import Annotated

from fastapi import APIRouter, File, Form, Request, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from taxrecon.api.deps import get_engine
from taxrecon.api.errors import (
    StorageLimitReachedError,
    TaxReconError,
    UploadTooLargeError,
)
from taxrecon.api.schemas import IngestReport, SnapshotOut
from taxrecon.config import get_settings
from taxrecon.engine.parsers.templates import snapshot_template
from taxrecon.models import Snapshot
from taxrecon.services.snapshots import (
    SnapshotStore,
    StorageLimitReached,
    UploadTooLarge,
    ensure_demo_org,
)

router = APIRouter(prefix="/snapshots", tags=["snapshots"])

_PERIOD = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def _check_period(period: str) -> str:
    if not _PERIOD.match(period):
        raise TaxReconError(f"period must be YYYY-MM, got {period!r}")
    return period


def _demo_org_id(request: Request) -> str:
    """Until sign-in lands (phase P6a), requests act on the bootstrapped demo org."""
    return str(ensure_demo_org(get_engine(request)).id)


@router.post("", response_model=IngestReport, status_code=201)
def upload_snapshot(
    request: Request,
    kind: Annotated[str, Form(...)],
    period: Annotated[str, Form(...)],
    file: Annotated[UploadFile, File(...)],
) -> IngestReport:
    """Store an uploaded file by sha256, parse it and return the ingest report."""
    _check_period(period)
    org_id = _demo_org_id(request)
    payload = file.file.read()
    store = SnapshotStore(get_engine(request), get_settings())
    try:
        stored = store.store(org_id, kind, period, file.filename or "upload.bin", payload)
    except UploadTooLarge as exc:
        raise UploadTooLargeError(str(exc)) from exc
    except StorageLimitReached as exc:
        raise StorageLimitReachedError(str(exc)) from exc
    except ValueError as exc:
        raise TaxReconError(str(exc)) from exc
    return IngestReport(
        snapshot=SnapshotOut.model_validate(stored.snapshot),
        rows=stored.rows,
        rejected=stored.rejected,
        duplicate=stored.duplicate,
        error=stored.error,
    )


@router.get("/template/{kind}")
def download_template(kind: str) -> Response:
    """Downloadable sample upload for a snapshot kind."""
    try:
        template = snapshot_template(kind)
    except ValueError as exc:
        raise TaxReconError(str(exc)) from exc
    return Response(
        content=template.content,
        media_type=template.media_type,
        headers={"Content-Disposition": f'attachment; filename="{template.filename}"'},
    )


@router.get("", response_model=list[SnapshotOut])
def list_snapshots(request: Request, period: str | None = None) -> list[SnapshotOut]:
    org_id = _demo_org_id(request)
    statement = (
        select(Snapshot).where(Snapshot.org_id == org_id).order_by(Snapshot.uploaded_at.desc())
    )
    if period is not None:
        statement = statement.where(Snapshot.period == _check_period(period))
    with Session(get_engine(request)) as session:
        return [SnapshotOut.model_validate(row) for row in session.scalars(statement)]
