"""Models for migration 0001_foundation (plan 05 §5, task P1-01).

Tables: orgs, app_meta, snapshots, invoice_lines, recon_runs, matches, jobs.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    false,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from taxrecon.db.base import Base, utcnow


def new_id() -> str:
    return str(uuid.uuid4())


class Org(Base):
    __tablename__ = "orgs"
    __table_args__ = (
        CheckConstraint("kind IN ('demo','customer')", name="kind_valid"),
        Index(
            "uq_orgs_one_demo",
            "kind",
            unique=True,
            sqlite_where=text("kind = 'demo'"),
            postgresql_where=text("kind = 'demo'"),
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    slug: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    kind: Mapped[str] = mapped_column(
        Text, nullable=False, default="customer", server_default="customer"
    )
    last_activity_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AppMeta(Base):
    __tablename__ = "app_meta"

    key: Mapped[str] = mapped_column(Text, primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )


class Snapshot(Base):
    __tablename__ = "snapshots"
    __table_args__ = (
        UniqueConstraint("org_id", "kind", "period", "sha256"),
        CheckConstraint("kind IN ('register','gstr2b','ims','gstr1','gstr3b')", name="kind_valid"),
        CheckConstraint("storage IN ('fs','db')", name="storage_valid"),
        CheckConstraint("status IN ('parsed','failed')", name="status_valid"),
        Index("ix_snapshots_org_id_kind_period", "org_id", "kind", "period"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    org_id: Mapped[str] = mapped_column(String(36), ForeignKey("orgs.id"), nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    period: Mapped[str] = mapped_column(String(7), nullable=False)
    filename: Mapped[str] = mapped_column(Text, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    storage: Mapped[str] = mapped_column(Text, nullable=False)
    storage_path: Mapped[str | None] = mapped_column(Text)
    raw_bytes: Mapped[bytes | None] = mapped_column(LargeBinary)
    stored_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    row_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    status: Mapped[str] = mapped_column(Text, nullable=False)
    report_json: Mapped[str | None] = mapped_column(Text)
    uploaded_by: Mapped[str | None] = mapped_column(String(36))
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    @property
    def error(self) -> str | None:
        """Whole-file failure reason kept in `report_json`, surfaced in the API schema."""
        if not self.report_json:
            return None
        reason = json.loads(self.report_json).get("error")
        return reason if isinstance(reason, str) else None


class InvoiceLine(Base):
    __tablename__ = "invoice_lines"
    __table_args__ = (
        CheckConstraint("side IN ('register','gstr2b')", name="side_valid"),
        CheckConstraint(
            "doc_type IN ('invoice','credit_note','debit_note','amendment')", name="doc_type_valid"
        ),
        Index("ix_invoice_lines_org_id_snapshot_id", "org_id", "snapshot_id"),
        Index("ix_invoice_lines_org_id_gstin_invoice_key", "org_id", "gstin", "invoice_key"),
        Index("ix_invoice_lines_org_id_invoice_date", "org_id", "invoice_date"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    org_id: Mapped[str] = mapped_column(String(36), ForeignKey("orgs.id"), nullable=False)
    snapshot_id: Mapped[str] = mapped_column(String(36), ForeignKey("snapshots.id"), nullable=False)
    side: Mapped[str] = mapped_column(Text, nullable=False)
    source_row_no: Mapped[int] = mapped_column(Integer, nullable=False)
    gstin: Mapped[str] = mapped_column(Text, nullable=False)
    gstin_valid: Mapped[bool] = mapped_column(Boolean, nullable=False)
    party_name: Mapped[str | None] = mapped_column(Text)
    invoice_no_raw: Mapped[str] = mapped_column(Text, nullable=False)
    invoice_no_norm: Mapped[str] = mapped_column(Text, nullable=False)
    invoice_key: Mapped[str] = mapped_column(Text, nullable=False)
    invoice_date: Mapped[str] = mapped_column(String(10), nullable=False)
    doc_type: Mapped[str] = mapped_column(
        Text, nullable=False, default="invoice", server_default="invoice"
    )
    amendment_of: Mapped[str | None] = mapped_column(Text)
    is_rcm: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    is_duplicate: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    taxable_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    igst_paise: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    cgst_paise: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    sgst_paise: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    cess_paise: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    total_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    raw_json: Mapped[str] = mapped_column(Text, nullable=False)


class ReconRun(Base):
    __tablename__ = "recon_runs"
    __table_args__ = (
        CheckConstraint("status IN ('queued','running','completed','failed')", name="status_valid"),
        Index("ix_recon_runs_org_id_period_created_at", "org_id", "period", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    org_id: Mapped[str] = mapped_column(String(36), ForeignKey("orgs.id"), nullable=False)
    period: Mapped[str] = mapped_column(String(7), nullable=False)
    status: Mapped[str] = mapped_column(
        Text, nullable=False, default="queued", server_default="queued"
    )
    engine_version: Mapped[str | None] = mapped_column(Text)
    rules_version: Mapped[str | None] = mapped_column(Text)
    snapshot_ids_json: Mapped[str | None] = mapped_column(Text)
    summary_json: Mapped[str | None] = mapped_column(Text)
    error: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[str | None] = mapped_column(String(36))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Match(Base):
    __tablename__ = "matches"
    __table_args__ = (
        UniqueConstraint("run_id", "register_line_id", "gstr2b_line_id"),
        CheckConstraint(
            "bucket IN ('matched','matched_with_diff','open','missing','ambiguous')",
            name="bucket_valid",
        ),
        CheckConstraint("tier IN ('T0','T1','T2','T3')", name="tier_valid"),
        Index("ix_matches_run_id_bucket", "run_id", "bucket"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    org_id: Mapped[str] = mapped_column(String(36), ForeignKey("orgs.id"), nullable=False)
    run_id: Mapped[str] = mapped_column(String(36), ForeignKey("recon_runs.id"), nullable=False)
    register_line_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("invoice_lines.id"))
    gstr2b_line_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("invoice_lines.id"))
    bucket: Mapped[str] = mapped_column(Text, nullable=False)
    tier: Mapped[str | None] = mapped_column(Text)
    score: Mapped[float | None] = mapped_column(Float)
    method_notes_json: Mapped[str | None] = mapped_column(Text)
    tax_diff_json: Mapped[str | None] = mapped_column(Text)


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (
        UniqueConstraint("org_id", "run_key"),
        CheckConstraint("status IN ('queued','running','done','failed')", name="status_valid"),
        Index("ix_jobs_status_run_after", "status", "run_after"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    org_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("orgs.id"))
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    run_key: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        Text, nullable=False, default="queued", server_default="queued"
    )
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    run_after: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    instance_id: Mapped[str | None] = mapped_column(Text)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
