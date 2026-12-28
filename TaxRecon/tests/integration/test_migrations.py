"""Migration 0001_foundation on a fresh temp SQLite file and on Postgres (plan 05 P1-01).

Postgres tests need TAXRECON_TEST_POSTGRES_URL pointing at the disposable server from
deploy/docker-compose.postgres.yml; each Postgres test creates and drops its own database.
"""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import Engine, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from taxrecon import models
from taxrecon.db.base import Base
from taxrecon.db.engine import (
    acquire_advisory_xact_lock,
    advisory_lock_key,
    create_db_engine,
    normalise_database_url,
)
from taxrecon.db.migrate import downgrade_base, upgrade_head

FOUNDATION_TABLES = {
    "orgs",
    "app_meta",
    "snapshots",
    "invoice_lines",
    "recon_runs",
    "matches",
    "jobs",
}
HEAD_REVISION = "0002_demo_fields"
POSTGRES_ENV = "TAXRECON_TEST_POSTGRES_URL"
RAW_BYTES = b"\x1f\x8b\x08\x00invoice-bytes\x00\xff"
GSTIN = "27AAAPZ1234C1ZV"


@pytest.fixture
def sqlite_url(tmp_path: Path) -> str:
    return f"sqlite:///{(tmp_path / 'taxrecon.db').as_posix()}"


@pytest.fixture
def postgres_url() -> Iterator[str | None]:
    base_url = os.environ.get(POSTGRES_ENV)
    if not base_url:
        yield None  # the Postgres tests return early; CI and the compose rehearsal set this
        return
    admin_url = normalise_database_url(base_url)
    admin = sa.create_engine(admin_url, isolation_level="AUTOCOMMIT")
    name = f"taxrecon_test_{uuid.uuid4().hex[:12]}"
    with admin.connect() as conn:
        conn.execute(sa.text(f'CREATE DATABASE "{name}"'))
    target = sa.make_url(admin_url).set(database=name).render_as_string(hide_password=False)
    try:
        yield target
    finally:
        with admin.connect() as conn:
            conn.execute(sa.text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin.dispose()


def _versions(conn: sa.Connection) -> list[str]:
    if "alembic_version" not in inspect(conn).get_table_names():
        return []
    return list(conn.execute(sa.text("SELECT version_num FROM alembic_version")).scalars())


def _assert_schema_matches_models(engine: Engine) -> None:
    with engine.connect() as conn:
        inspector = inspect(conn)
        assert set(inspector.get_table_names()) == FOUNDATION_TABLES | {"alembic_version"}
        assert _versions(conn) == [HEAD_REVISION]
        assert compare_metadata(MigrationContext.configure(conn), Base.metadata) == []
        for name, table in Base.metadata.tables.items():
            columns = {column["name"]: column for column in inspector.get_columns(name)}
            assert set(columns) == set(table.columns.keys()), f"{name} columns differ"
            for column in table.columns:
                assert columns[column.name]["nullable"] is column.nullable, (
                    f"{name}.{column.name} nullability differs"
                )


def _assert_downgraded(engine: Engine) -> None:
    with engine.connect() as conn:
        assert set(inspect(conn).get_table_names()) == {"alembic_version"}
        assert _versions(conn) == []


def _snapshot(org_id: str, sha: str) -> models.Snapshot:
    return models.Snapshot(
        org_id=org_id,
        kind="gstr2b",
        period="2026-11",
        filename="gstr2b.json",
        sha256=sha,
        size_bytes=len(RAW_BYTES),
        storage="db",
        raw_bytes=RAW_BYTES,
        stored_bytes=len(RAW_BYTES),
        row_count=2,
        status="parsed",
    )


def _line(org_id: str, snapshot_id: str, side: str, row_no: int) -> models.InvoiceLine:
    return models.InvoiceLine(
        org_id=org_id,
        snapshot_id=snapshot_id,
        side=side,
        source_row_no=row_no,
        gstin=GSTIN,
        gstin_valid=True,
        invoice_no_raw="INV/0027/26-27",
        invoice_no_norm="inv 27",
        invoice_key="27",
        invoice_date="2026-11-05",
        taxable_paise=10_000,
        igst_paise=1_800,
        total_paise=11_800,
        raw_json="{}",
    )


def _seed_and_read_back(engine: Engine) -> None:
    with Session(engine) as session:
        org = models.Org(name="Demo Org", slug="demo-org", kind="demo")
        session.add(org)
        session.flush()
        snapshot = _snapshot(org.id, "a" * 64)
        session.add(snapshot)
        session.flush()
        register = _line(org.id, snapshot.id, "register", 1)
        gstr2b = _line(org.id, snapshot.id, "gstr2b", 1)
        run = models.ReconRun(
            org_id=org.id, period="2026-11", engine_version="0.1.0", rules_version="v0"
        )
        session.add_all([register, gstr2b, run, models.AppMeta(key="schema_note", value="ok")])
        session.flush()
        session.add(
            models.Match(
                org_id=org.id,
                run_id=run.id,
                register_line_id=register.id,
                gstr2b_line_id=gstr2b.id,
                bucket="matched",
                tier="T0",
                score=1.0,
            )
        )
        session.add(
            models.Job(org_id=None, kind="backup", payload_json="{}", run_key="backup:2026-12-28")
        )
        session.commit()
        org_id, snapshot_id, run_id = org.id, snapshot.id, run.id

    with Session(engine) as session:
        org = session.get(models.Org, org_id)
        assert org is not None
        assert len(org.id) == 36
        assert org.kind == "demo"
        snapshot = session.get(models.Snapshot, snapshot_id)
        assert snapshot is not None
        assert snapshot.raw_bytes == RAW_BYTES
        assert snapshot.row_count == 2
        statement = sa.select(models.InvoiceLine).order_by(models.InvoiceLine.side)
        lines = session.scalars(statement).all()
        assert [line.side for line in lines] == ["gstr2b", "register"]
        assert all(line.doc_type == "invoice" and line.is_rcm is False for line in lines)
        run = session.get(models.ReconRun, run_id)
        assert run is not None and run.status == "queued"
        match = session.scalars(sa.select(models.Match)).one()
        assert (match.bucket, match.tier, match.score) == ("matched", "T0", 1.0)
        meta = session.get(models.AppMeta, "schema_note")
        assert meta is not None and meta.value == "ok" and meta.updated_at is not None
        job = session.scalars(sa.select(models.Job)).one()
        assert job.org_id is None and job.status == "queued" and job.attempts == 0


def _assert_one_demo_org_and_fk(engine: Engine, *, demo_present: bool = False) -> None:
    if not demo_present:
        with Session(engine) as session:
            session.add(models.Org(name="Demo", slug="demo", kind="demo"))
            session.commit()
    with pytest.raises(IntegrityError), Session(engine) as session:
        session.add(models.Org(name="Demo 2", slug="demo-2", kind="demo"))
        session.commit()
    with Session(engine) as session:
        session.add(models.Org(name="Customer", slug="customer", kind="customer"))
        session.commit()
    with pytest.raises(IntegrityError), Session(engine) as session:
        session.add(_snapshot(str(uuid.uuid4()), "b" * 64))
        session.commit()


def test_sqlite_upgrade_head_matches_models(sqlite_url: str) -> None:
    upgrade_head(sqlite_url)
    engine = create_db_engine(sqlite_url)
    try:
        _assert_schema_matches_models(engine)
    finally:
        engine.dispose()


def test_sqlite_pragmas_on_connect(sqlite_url: str) -> None:
    engine = create_db_engine(sqlite_url)
    try:
        with engine.connect() as conn:
            assert conn.execute(sa.text("PRAGMA journal_mode")).scalar_one().lower() == "wal"
            assert conn.execute(sa.text("PRAGMA foreign_keys")).scalar_one() == 1
            assert conn.execute(sa.text("PRAGMA busy_timeout")).scalar_one() == 5000
            assert conn.execute(sa.text("PRAGMA synchronous")).scalar_one() == 1
    finally:
        engine.dispose()


def test_sqlite_round_trip(sqlite_url: str) -> None:
    upgrade_head(sqlite_url)
    engine = create_db_engine(sqlite_url)
    try:
        _seed_and_read_back(engine)
    finally:
        engine.dispose()


def test_sqlite_one_demo_org_and_org_fk(sqlite_url: str) -> None:
    upgrade_head(sqlite_url)
    engine = create_db_engine(sqlite_url)
    try:
        _assert_one_demo_org_and_fk(engine)
    finally:
        engine.dispose()


def test_sqlite_job_run_key_unique_per_org(sqlite_url: str) -> None:
    upgrade_head(sqlite_url)
    engine = create_db_engine(sqlite_url)
    try:
        with Session(engine) as session:
            org = models.Org(name="Org", slug="org", kind="customer")
            session.add(org)
            session.flush()
            session.add(models.Job(org_id=org.id, kind="run", payload_json="{}", run_key="r1"))
            session.commit()
        with pytest.raises(IntegrityError), Session(engine) as session:
            org = session.scalars(sa.select(models.Org)).one()
            session.add(models.Job(org_id=org.id, kind="run", payload_json="{}", run_key="r1"))
            session.commit()
    finally:
        engine.dispose()


def test_sqlite_downgrade_base_empties_the_schema(sqlite_url: str) -> None:
    upgrade_head(sqlite_url)
    downgrade_base(sqlite_url)
    engine = create_db_engine(sqlite_url)
    try:
        _assert_downgraded(engine)
    finally:
        engine.dispose()


def test_advisory_lock_is_a_noop_on_sqlite(sqlite_url: str) -> None:
    upgrade_head(sqlite_url)
    engine = create_db_engine(sqlite_url)
    try:
        with Session(engine) as session:
            acquire_advisory_xact_lock(session, "quota:demo:2026-12-28")
            session.commit()
    finally:
        engine.dispose()


def test_database_url_normalisation() -> None:
    assert normalise_database_url("postgres://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert normalise_database_url("postgresql://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert (
        normalise_database_url("postgresql+psycopg://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    )
    assert normalise_database_url("sqlite:///tmp/x.db") == "sqlite:///tmp/x.db"


def test_advisory_lock_key_is_stable_signed_64bit() -> None:
    key = advisory_lock_key("quota:demo:2026-12-28")
    assert key == advisory_lock_key("quota:demo:2026-12-28")
    assert key != advisory_lock_key("quota:demo:2026-12-29")
    assert -(2**63) <= key < 2**63


def test_postgres_upgrade_matches_models_and_downgrades(postgres_url: str | None) -> None:
    if postgres_url is None:
        return  # needs TAXRECON_TEST_POSTGRES_URL (deploy/docker-compose.postgres.yml)
    upgrade_head(postgres_url)
    engine = create_db_engine(postgres_url)
    try:
        _assert_schema_matches_models(engine)
        with engine.connect() as conn:
            indexdef = conn.execute(
                sa.text(
                    "SELECT indexdef FROM pg_indexes "
                    "WHERE tablename = 'orgs' AND indexname = 'uq_orgs_one_demo'"
                )
            ).scalar_one()
            assert "UNIQUE INDEX" in indexdef
            assert "WHERE (kind = 'demo'::text)" in indexdef
    finally:
        engine.dispose()
    downgrade_base(postgres_url)
    engine = create_db_engine(postgres_url)
    try:
        _assert_downgraded(engine)
    finally:
        engine.dispose()


def test_postgres_round_trip_and_constraints(postgres_url: str | None) -> None:
    if postgres_url is None:
        return  # needs TAXRECON_TEST_POSTGRES_URL (deploy/docker-compose.postgres.yml)
    upgrade_head(postgres_url)
    engine = create_db_engine(postgres_url)
    try:
        _seed_and_read_back(engine)
        _assert_one_demo_org_and_fk(engine, demo_present=True)
    finally:
        engine.dispose()


def test_postgres_advisory_xact_lock_serialises(postgres_url: str | None) -> None:
    if postgres_url is None:
        return  # needs TAXRECON_TEST_POSTGRES_URL (deploy/docker-compose.postgres.yml)
    upgrade_head(postgres_url)
    engine = create_db_engine(postgres_url)
    name = "quota:demo:2026-12-28"
    key = advisory_lock_key(name)
    try:
        with Session(engine) as holder:
            acquire_advisory_xact_lock(holder, name)
            held = holder.execute(
                sa.text(
                    "SELECT count(*) FROM pg_locks WHERE locktype = 'advisory' "
                    "AND granted AND pid = pg_backend_pid()"
                )
            ).scalar_one()
            assert held >= 1
            with engine.connect() as contender:
                contender.execute(sa.text("SET lock_timeout = '200ms'"))
                with pytest.raises(sa.exc.OperationalError, match="lock timeout"):
                    contender.execute(sa.text("SELECT pg_advisory_xact_lock(:key)"), {"key": key})
                contender.rollback()
            holder.commit()
        with engine.connect() as after:
            after.execute(sa.text("SET lock_timeout = '2s'"))
            after.execute(sa.text("SELECT pg_advisory_xact_lock(:key)"), {"key": key})
            after.rollback()
    finally:
        engine.dispose()
