"""Foundation tables: orgs, app_meta, snapshots, invoice_lines, recon_runs, matches, jobs.

Revision ID: 0001_foundation
Revises:
Create Date: 2026-12-28
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_foundation"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "orgs",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("slug", sa.Text(), nullable=False),
        sa.Column("kind", sa.Text(), server_default="customer", nullable=False),
        sa.Column("last_activity_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_orgs"),
        sa.UniqueConstraint("slug", name="uq_orgs_slug"),
        sa.CheckConstraint("kind IN ('demo','customer')", name="ck_orgs_kind_valid"),
    )
    op.create_index(
        "uq_orgs_one_demo",
        "orgs",
        ["kind"],
        unique=True,
        sqlite_where=sa.text("kind = 'demo'"),
        postgresql_where=sa.text("kind = 'demo'"),
    )

    op.create_table(
        "app_meta",
        sa.Column("key", sa.Text(), nullable=False),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("key", name="pk_app_meta"),
    )

    op.create_table(
        "snapshots",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("org_id", sa.String(36), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("period", sa.String(7), nullable=False),
        sa.Column("filename", sa.Text(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("storage", sa.Text(), nullable=False),
        sa.Column("storage_path", sa.Text(), nullable=True),
        sa.Column("raw_bytes", sa.LargeBinary(), nullable=True),
        sa.Column("stored_bytes", sa.Integer(), nullable=False),
        sa.Column("row_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("report_json", sa.Text(), nullable=True),
        sa.Column("uploaded_by", sa.String(36), nullable=True),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_snapshots"),
        sa.ForeignKeyConstraint(["org_id"], ["orgs.id"], name="fk_snapshots_org_id_orgs"),
        sa.UniqueConstraint(
            "org_id", "kind", "period", "sha256", name="uq_snapshots_org_id_kind_period_sha256"
        ),
        sa.CheckConstraint(
            "kind IN ('register','gstr2b','ims','gstr1','gstr3b')",
            name="ck_snapshots_kind_valid",
        ),
        sa.CheckConstraint("storage IN ('fs','db')", name="ck_snapshots_storage_valid"),
        sa.CheckConstraint("status IN ('parsed','failed')", name="ck_snapshots_status_valid"),
    )
    op.create_index("ix_snapshots_org_id_kind_period", "snapshots", ["org_id", "kind", "period"])

    op.create_table(
        "invoice_lines",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("org_id", sa.String(36), nullable=False),
        sa.Column("snapshot_id", sa.String(36), nullable=False),
        sa.Column("side", sa.Text(), nullable=False),
        sa.Column("source_row_no", sa.Integer(), nullable=False),
        sa.Column("gstin", sa.Text(), nullable=False),
        sa.Column("gstin_valid", sa.Boolean(), nullable=False),
        sa.Column("invoice_no_raw", sa.Text(), nullable=False),
        sa.Column("invoice_no_norm", sa.Text(), nullable=False),
        sa.Column("invoice_key", sa.Text(), nullable=False),
        sa.Column("invoice_date", sa.String(10), nullable=False),
        sa.Column("doc_type", sa.Text(), server_default="invoice", nullable=False),
        sa.Column("amendment_of", sa.Text(), nullable=True),
        sa.Column("is_rcm", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("is_duplicate", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("taxable_paise", sa.Integer(), nullable=False),
        sa.Column("igst_paise", sa.Integer(), server_default="0", nullable=False),
        sa.Column("cgst_paise", sa.Integer(), server_default="0", nullable=False),
        sa.Column("sgst_paise", sa.Integer(), server_default="0", nullable=False),
        sa.Column("cess_paise", sa.Integer(), server_default="0", nullable=False),
        sa.Column("total_paise", sa.Integer(), nullable=False),
        sa.Column("raw_json", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_invoice_lines"),
        sa.ForeignKeyConstraint(["org_id"], ["orgs.id"], name="fk_invoice_lines_org_id_orgs"),
        sa.ForeignKeyConstraint(
            ["snapshot_id"], ["snapshots.id"], name="fk_invoice_lines_snapshot_id_snapshots"
        ),
        sa.CheckConstraint("side IN ('register','gstr2b')", name="ck_invoice_lines_side_valid"),
        sa.CheckConstraint(
            "doc_type IN ('invoice','credit_note','debit_note','amendment')",
            name="ck_invoice_lines_doc_type_valid",
        ),
    )
    op.create_index(
        "ix_invoice_lines_org_id_snapshot_id", "invoice_lines", ["org_id", "snapshot_id"]
    )
    op.create_index(
        "ix_invoice_lines_org_id_gstin_invoice_key",
        "invoice_lines",
        ["org_id", "gstin", "invoice_key"],
    )
    op.create_index(
        "ix_invoice_lines_org_id_invoice_date", "invoice_lines", ["org_id", "invoice_date"]
    )

    op.create_table(
        "recon_runs",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("org_id", sa.String(36), nullable=False),
        sa.Column("period", sa.String(7), nullable=False),
        sa.Column("status", sa.Text(), server_default="queued", nullable=False),
        sa.Column("engine_version", sa.Text(), nullable=True),
        sa.Column("rules_version", sa.Text(), nullable=True),
        sa.Column("snapshot_ids_json", sa.Text(), nullable=True),
        sa.Column("summary_json", sa.Text(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("created_by", sa.String(36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_recon_runs"),
        sa.ForeignKeyConstraint(["org_id"], ["orgs.id"], name="fk_recon_runs_org_id_orgs"),
        sa.CheckConstraint(
            "status IN ('queued','running','completed','failed')",
            name="ck_recon_runs_status_valid",
        ),
    )
    op.create_index(
        "ix_recon_runs_org_id_period_created_at",
        "recon_runs",
        ["org_id", "period", "created_at"],
    )

    op.create_table(
        "matches",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("org_id", sa.String(36), nullable=False),
        sa.Column("run_id", sa.String(36), nullable=False),
        sa.Column("register_line_id", sa.String(36), nullable=True),
        sa.Column("gstr2b_line_id", sa.String(36), nullable=True),
        sa.Column("bucket", sa.Text(), nullable=False),
        sa.Column("tier", sa.Text(), nullable=True),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column("method_notes_json", sa.Text(), nullable=True),
        sa.Column("tax_diff_json", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_matches"),
        sa.ForeignKeyConstraint(["org_id"], ["orgs.id"], name="fk_matches_org_id_orgs"),
        sa.ForeignKeyConstraint(["run_id"], ["recon_runs.id"], name="fk_matches_run_id_recon_runs"),
        sa.ForeignKeyConstraint(
            ["register_line_id"],
            ["invoice_lines.id"],
            name="fk_matches_register_line_id_invoice_lines",
        ),
        sa.ForeignKeyConstraint(
            ["gstr2b_line_id"],
            ["invoice_lines.id"],
            name="fk_matches_gstr2b_line_id_invoice_lines",
        ),
        sa.UniqueConstraint(
            "run_id",
            "register_line_id",
            "gstr2b_line_id",
            name="uq_matches_run_id_register_line_id_gstr2b_line_id",
        ),
        sa.CheckConstraint(
            "bucket IN ('matched','matched_with_diff','open','missing','ambiguous')",
            name="ck_matches_bucket_valid",
        ),
        sa.CheckConstraint("tier IN ('T0','T1','T2','T3')", name="ck_matches_tier_valid"),
    )
    op.create_index("ix_matches_run_id_bucket", "matches", ["run_id", "bucket"])

    op.create_table(
        "jobs",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("org_id", sa.String(36), nullable=True),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("payload_json", sa.Text(), nullable=False),
        sa.Column("run_key", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), server_default="queued", nullable=False),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("run_after", sa.DateTime(timezone=True), nullable=False),
        sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("heartbeat_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("instance_id", sa.Text(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_jobs"),
        sa.ForeignKeyConstraint(["org_id"], ["orgs.id"], name="fk_jobs_org_id_orgs"),
        sa.UniqueConstraint("org_id", "run_key", name="uq_jobs_org_id_run_key"),
        sa.CheckConstraint(
            "status IN ('queued','running','done','failed')", name="ck_jobs_status_valid"
        ),
    )
    op.create_index("ix_jobs_status_run_after", "jobs", ["status", "run_after"])


def downgrade() -> None:
    op.drop_index("ix_jobs_status_run_after", table_name="jobs")
    op.drop_table("jobs")
    op.drop_index("ix_matches_run_id_bucket", table_name="matches")
    op.drop_table("matches")
    op.drop_index("ix_recon_runs_org_id_period_created_at", table_name="recon_runs")
    op.drop_table("recon_runs")
    op.drop_index("ix_invoice_lines_org_id_invoice_date", table_name="invoice_lines")
    op.drop_index("ix_invoice_lines_org_id_gstin_invoice_key", table_name="invoice_lines")
    op.drop_index("ix_invoice_lines_org_id_snapshot_id", table_name="invoice_lines")
    op.drop_table("invoice_lines")
    op.drop_index("ix_snapshots_org_id_kind_period", table_name="snapshots")
    op.drop_table("snapshots")
    op.drop_table("app_meta")
    op.drop_index("uq_orgs_one_demo", table_name="orgs")
    op.drop_table("orgs")
