"""Snapshot storage and ingest (plan 05 §7.1, P1-02).

Each upload is stored once by its sha256 (immutable), deduplicated per org, checked
against the upload and storage caps, parsed by the engine parser and, for GSTR-2B,
mirrored into `invoice_lines` with the portal's raw row kept as evidence.
"""

from __future__ import annotations

import gzip
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from taxrecon.config import Settings
from taxrecon.engine import normalise
from taxrecon.engine.parsers import ParserError, ParseResult, parser_for
from taxrecon.models import InvoiceLine, Org, Snapshot

DEMO_ORG_SLUG = "demo"
NO_ROWS_MESSAGES = {
    "gstr2b": "no invoice rows found in the GSTR-2B document",
    "register": "no invoice rows found in the register file",
}
SIDES = {"gstr2b": "gstr2b", "register": "register"}


class UploadTooLarge(ValueError):
    """The file exceeds the per-upload cap."""


class StorageLimitReached(ValueError):
    """The org's stored snapshots would exceed the per-org cap."""


@dataclass(frozen=True)
class StoredSnapshot:
    snapshot: Snapshot
    rows: int
    rejected: int
    duplicate: bool
    error: str | None


def ensure_demo_org(engine: Engine) -> Org:
    """Return the bootstrapped demo org, creating it on first use."""
    with Session(engine) as session:
        org = session.scalars(select(Org).where(Org.slug == DEMO_ORG_SLUG)).first()
        if org is not None:
            return org
        org = Org(name="Demo Org", slug=DEMO_ORG_SLUG, kind="demo")
        session.add(org)
        session.commit()
        session.refresh(org)
        return org


class SnapshotStore:
    def __init__(self, engine: Engine, settings: Settings) -> None:
        self._engine = engine
        self._settings = settings

    def _org_upload_bytes(self, session: Session, org_id: str) -> int:
        """Uploaded (uncompressed) bytes, so the cap does not depend on the storage codec."""
        total = session.execute(
            select(func.coalesce(func.sum(Snapshot.size_bytes), 0)).where(Snapshot.org_id == org_id)
        ).scalar_one()
        return int(total)

    def _exceeds_storage_cap(self, session: Session, org_id: str, incoming: int) -> bool:
        cap_mb = self._settings.storage_per_org_mb
        if cap_mb <= 0:
            return False
        return self._org_upload_bytes(session, org_id) + incoming > cap_mb * 1024 * 1024

    def _fs_path(self, org_id: str, period: str, digest: str, gz: bool) -> Path:
        suffix = ".gz" if gz else ""
        return Path(self._settings.data_dir) / "snapshots" / org_id / period / f"{digest}{suffix}"

    def _existing(self, session: Session, org_id: str, digest: str) -> Snapshot | None:
        return session.scalars(
            select(Snapshot).where(Snapshot.org_id == org_id, Snapshot.sha256 == digest)
        ).first()

    def store(
        self, org_id: str, kind: str, period: str, filename: str, payload: bytes
    ) -> StoredSnapshot:
        parser = parser_for(kind)
        if parser is None:
            raise ValueError(f"unknown snapshot kind {kind!r}")
        if len(payload) > self._settings.upload_max_mb * 1024 * 1024:
            raise UploadTooLarge(f"file is larger than the {self._settings.upload_max_mb} MB cap")
        digest = hashlib.sha256(payload).hexdigest()
        with Session(self._engine) as session:
            if session.get(Org, org_id) is None:
                raise ValueError(f"unknown org {org_id!r}")
            duplicate = self._existing(session, org_id, digest)
            if duplicate is not None:
                return StoredSnapshot(
                    snapshot=duplicate,
                    rows=duplicate.row_count,
                    rejected=0,
                    duplicate=True,
                    error=None,
                )
            result: ParseResult | None
            try:
                result = parser(payload)
                status, error = "parsed", None
            except ParserError as exc:
                result, status, error = None, "failed", str(exc)
            if status == "parsed" and result is not None and not result.rows:
                no_rows = NO_ROWS_MESSAGES.get(kind, "no invoice rows found in the uploaded file")
                result, status, error = None, "failed", no_rows
            rows = len(result.rows) if result is not None else 0
            rejected = len(result.rejected) if result is not None else 0
            gz = kind == "gstr2b"
            stored_payload = gzip.compress(payload, mtime=0) if gz else payload
            if self._exceeds_storage_cap(session, org_id, len(payload)):
                cap = self._settings.storage_per_org_mb
                raise StorageLimitReached(f"org storage would exceed the {cap} MB cap")
            use_fs = self._settings.snapshot_storage == "fs"
            storage_path = None
            if use_fs:
                path = self._fs_path(org_id, period, digest, gz)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(stored_payload)
                storage_path = path.relative_to(self._settings.data_dir).as_posix()
            report = {
                "rows": rows,
                "rejected": rejected,
                "reasons": [{"row": r.row, "reason": r.reason} for r in result.rejected]
                if result is not None
                else [],
                "error": error,
            }
            snapshot = Snapshot(
                org_id=org_id,
                kind=kind,
                period=period,
                filename=filename,
                sha256=digest,
                size_bytes=len(payload),
                storage="fs" if use_fs else "db",
                storage_path=storage_path,
                stored_bytes=len(stored_payload),
                row_count=rows if status == "parsed" else 0,
                status=status,
                report_json=json.dumps(report),
                raw_bytes=None if use_fs else stored_payload,
            )
            session.add(snapshot)
            session.flush()
            if result is not None:
                self._add_lines(session, snapshot, result)
            session.commit()
            session.refresh(snapshot)
            return StoredSnapshot(
                snapshot=snapshot,
                rows=rows,
                rejected=rejected,
                duplicate=False,
                error=error,
            )

    def _add_lines(self, session: Session, snapshot: Snapshot, result: ParseResult) -> None:
        side = SIDES.get(snapshot.kind, snapshot.kind)
        engine_lines = [
            normalise.build_line(
                side=side,
                line_id=str(uuid4()),
                gstin=row.gstin,
                invoice_no=row.invoice_no,
                invoice_date=row.invoice_date,
                taxable_paise=row.taxable_paise,
                total_paise=row.total_paise,
                igst_paise=row.igst_paise,
                cgst_paise=row.cgst_paise,
                sgst_paise=row.sgst_paise,
                cess_paise=row.cess_paise,
                doc_type=row.doc_type,
                is_rcm=row.is_rcm,
                amendment_of=row.amendment_of,
            )
            for row in result.rows
        ]
        existing = [
            (line.side, line.gstin, line.invoice_key, line.total_paise)
            for line in session.scalars(
                select(InvoiceLine).where(
                    InvoiceLine.org_id == snapshot.org_id, InvoiceLine.side == side
                )
            )
        ]
        normalise.mark_duplicates(engine_lines, existing)
        session.add_all(
            [
                InvoiceLine(
                    id=line.line_id,
                    org_id=snapshot.org_id,
                    snapshot_id=snapshot.id,
                    side=side,
                    source_row_no=row.row_no,
                    gstin=line.gstin,
                    gstin_valid=line.gstin_valid,
                    party_name=row.party_name,
                    invoice_no_raw=row.invoice_no,
                    invoice_no_norm=line.invoice_no_norm,
                    invoice_key=line.invoice_key,
                    invoice_date=line.invoice_date,
                    taxable_paise=line.taxable_paise,
                    igst_paise=line.igst_paise,
                    cgst_paise=line.cgst_paise,
                    sgst_paise=line.sgst_paise,
                    cess_paise=line.cess_paise,
                    total_paise=line.total_paise,
                    doc_type=line.doc_type,
                    amendment_of=line.amendment_of,
                    is_rcm=line.is_rcm,
                    is_duplicate=line.is_duplicate,
                    raw_json=json.dumps(row.raw),
                )
                for line, row in zip(engine_lines, result.rows, strict=True)
            ]
        )
