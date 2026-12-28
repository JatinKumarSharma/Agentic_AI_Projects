"""Snapshot store, upload API and templates on a temp SQLite DB (plan 05 P1-02/P1-04)."""

from __future__ import annotations

import gzip
import hashlib
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from taxrecon.config import get_settings
from taxrecon.engine.parsers.gstr2b_json import UNSUPPORTED_STRUCTURE
from taxrecon.main import app
from taxrecon.models import InvoiceLine, Snapshot

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
GSTR2B_VALID = FIXTURES / "gstr2b" / "valid_2b.json"
TALLY_CSV = FIXTURES / "register" / "tally.csv"


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("TAXRECON_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("TAXRECON_DATABASE_URL", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    get_settings.cache_clear()
    app.state.engine = None
    yield TestClient(app)
    get_settings.cache_clear()
    app.state.engine = None


def _upload(
    client: TestClient,
    data: bytes,
    *,
    kind: str = "gstr2b",
    period: str = "2026-11",
    name: str = "upload.dat",
) -> httpx.Response:
    return client.post(
        "/api/v1/snapshots",
        data={"kind": kind, "period": period},
        files={"file": (name, data, "application/octet-stream")},
    )


def _lines() -> list[InvoiceLine]:
    with Session(app.state.engine) as session:
        return list(session.scalars(select(InvoiceLine)))


def test_upload_parses_gstr2b_and_mirrors_lines(client: TestClient) -> None:
    payload = GSTR2B_VALID.read_bytes()
    response = _upload(client, payload)
    assert response.status_code == 201
    body = response.json()
    assert body["rows"] == 3
    assert body["rejected"] == 0
    assert body["duplicate"] is False
    snapshot = body["snapshot"]
    assert snapshot["status"] == "parsed"
    assert snapshot["row_count"] == 3
    assert snapshot["error"] is None
    assert snapshot["sha256"] == hashlib.sha256(payload).hexdigest()
    assert snapshot["size_bytes"] == len(payload)
    assert snapshot["storage"] == "fs"

    lines = _lines()
    assert len(lines) == 3
    assert {line.side for line in lines} == {"gstr2b"}
    amendment = next(line for line in lines if line.doc_type == "amendment")
    assert amendment.amendment_of == "INV/0010/26-27"


def test_duplicate_upload_returns_existing_snapshot(client: TestClient) -> None:
    payload = GSTR2B_VALID.read_bytes()
    first = _upload(client, payload).json()
    second = _upload(client, payload).json()
    assert second["duplicate"] is True
    assert second["snapshot"]["id"] == first["snapshot"]["id"]
    assert second["rows"] == 3
    assert len(_lines()) == 3


def test_fs_storage_roundtrip(client: TestClient, tmp_path: Path) -> None:
    payload = GSTR2B_VALID.read_bytes()
    snapshot_id = _upload(client, payload).json()["snapshot"]["id"]
    with Session(app.state.engine) as session:
        row = session.get(Snapshot, snapshot_id)
        assert row is not None and row.storage_path is not None
        assert row.storage_path.startswith("snapshots/")
        path = tmp_path / row.storage_path
        assert path.is_relative_to(tmp_path / "snapshots")
        assert path.suffix == ".gz"
        assert gzip.decompress(path.read_bytes()) == payload
        assert row.stored_bytes < row.size_bytes


def test_db_storage_roundtrip(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TAXRECON_SNAPSHOT_STORAGE", "db")
    get_settings.cache_clear()
    payload = GSTR2B_VALID.read_bytes()
    body = _upload(client, payload).json()
    assert body["snapshot"]["storage"] == "db"
    with Session(app.state.engine) as session:
        row = session.get(Snapshot, body["snapshot"]["id"])
        assert row is not None and row.raw_bytes is not None
        assert row.storage_path is None
        assert gzip.decompress(bytes(row.raw_bytes)) == payload
        assert row.stored_bytes < row.size_bytes


def test_list_filters_by_period(client: TestClient) -> None:
    _upload(client, GSTR2B_VALID.read_bytes(), period="2026-11")
    _upload(client, TALLY_CSV.read_bytes(), kind="register", period="2026-10")
    everything = client.get("/api/v1/snapshots")
    assert everything.status_code == 200
    assert len(everything.json()) == 2
    november = client.get("/api/v1/snapshots", params={"period": "2026-11"}).json()
    assert len(november) == 1
    assert november[0]["kind"] == "gstr2b"
    bad = client.get("/api/v1/snapshots", params={"period": "2026-13"})
    assert bad.status_code == 400
    assert bad.json()["error"]["code"] == "bad_request"


def test_unknown_structure_marks_file_failed(client: TestClient) -> None:
    payload = (FIXTURES / "gstr2b" / "unsupported.json").read_bytes()
    response = _upload(client, payload)
    assert response.status_code == 201
    body = response.json()
    assert body["rows"] == 0
    assert body["snapshot"]["status"] == "failed"
    assert body["snapshot"]["row_count"] == 0
    assert body["snapshot"]["error"] == UNSUPPORTED_STRUCTURE
    assert body["error"] == UNSUPPORTED_STRUCTURE
    assert _lines() == []


def test_malformed_json_marks_file_failed(client: TestClient) -> None:
    payload = b'{"data": {"docdata":'
    body = _upload(client, payload).json()
    assert body["snapshot"]["status"] == "failed"
    assert body["snapshot"]["error"].startswith("invalid JSON")


def test_register_csv_upload_uses_register_side(client: TestClient) -> None:
    payload = TALLY_CSV.read_bytes()
    response = _upload(client, payload, kind="register", name="tally.csv")
    assert response.status_code == 201
    body = response.json()
    assert body["rows"] == 3
    assert body["snapshot"]["status"] == "parsed"
    lines = _lines()
    assert len(lines) == 3
    assert {line.side for line in lines} == {"register"}
    assert {line.doc_type for line in lines} == {"invoice", "credit_note", "amendment"}


def test_second_upload_flags_duplicate_and_keeps_bad_gstin(client: TestClient) -> None:
    first = _upload(client, TALLY_CSV.read_bytes(), kind="register", name="tally.csv").json()
    assert first["rows"] == 3
    second_csv = (
        b"Invoice No.,Invoice Date,Taxable Value,IGST,GSTIN,Invoice Value\n"
        b"INV/0027/26-27,05-11-2026,10000,1800,27AAPFU0939F1ZW,11800\n"
        b"BADCHK-1,07-11-2026,1000,0,27AAAPZ1234C1ZV,1000\n"
    )
    second = _upload(client, second_csv, kind="register", name="second.csv").json()
    assert second["rows"] == 2
    with Session(app.state.engine) as session:
        lines = list(
            session.scalars(
                select(InvoiceLine).where(InvoiceLine.snapshot_id == second["snapshot"]["id"])
            )
        )
    by_no = {line.invoice_no_raw: line for line in lines}
    assert by_no["INV/0027/26-27"].is_duplicate is True
    assert by_no["BADCHK-1"].is_duplicate is False
    assert by_no["BADCHK-1"].gstin_valid is False
    with Session(app.state.engine) as session:
        original = session.scalars(
            select(InvoiceLine).where(InvoiceLine.snapshot_id == first["snapshot"]["id"])
        ).all()
    assert all(line.is_duplicate is False for line in original)


def test_header_only_register_fails_with_no_rows_message(client: TestClient) -> None:
    payload = b"Invoice No.,Invoice Date,Taxable Value,GSTIN,Invoice Value\n"
    body = _upload(client, payload, kind="register", name="empty.csv").json()
    assert body["snapshot"]["status"] == "failed"
    assert body["snapshot"]["error"] == "no invoice rows found in the register file"


def test_oversize_upload_is_413_and_not_stored(client: TestClient) -> None:
    payload = b"{" + b" " * (10 * 1024 * 1024) + b"}"
    response = _upload(client, payload)
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "upload_too_large"
    assert client.get("/api/v1/snapshots").json() == []


def test_storage_cap_returns_507(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TAXRECON_STORAGE_PER_ORG_MB", "1")
    get_settings.cache_clear()
    doc = GSTR2B_VALID.read_bytes()
    first_payload = doc[:-2] + b', "pad": "' + b"x" * 600_000 + b'"}'
    second_payload = first_payload + b" "
    first = _upload(client, first_payload, period="2026-09")
    second = _upload(client, second_payload, period="2026-08")
    assert first.status_code == 201
    assert second.status_code == 507
    assert second.json()["error"]["code"] == "storage_limit_reached"


def test_invalid_kind_and_period_are_400(client: TestClient) -> None:
    payload = GSTR2B_VALID.read_bytes()
    bad_kind = _upload(client, payload, kind="ims")
    assert bad_kind.status_code == 400
    assert bad_kind.json()["error"]["code"] == "bad_request"
    bad_period = _upload(client, payload, period="2026-13")
    assert bad_period.status_code == 400


def test_template_download_and_roundtrip(client: TestClient) -> None:
    register = client.get("/api/v1/snapshots/template/register")
    assert register.status_code == 200
    assert register.headers["content-type"].startswith("text/csv")
    assert "taxrecon-register-template.csv" in register.headers["content-disposition"]
    assert register.text.splitlines()[0].startswith("gstin,invoice_no,invoice_date,taxable_value")
    uploaded = _upload(client, register.content, kind="register", name="template.csv")
    assert uploaded.status_code == 201
    assert uploaded.json()["rows"] == 1

    gstr2b = client.get("/api/v1/snapshots/template/gstr2b")
    assert gstr2b.status_code == 200
    assert "taxrecon-gstr2b-template.json" in gstr2b.headers["content-disposition"]
    uploaded_2b = _upload(client, gstr2b.content)
    assert uploaded_2b.status_code == 201
    assert uploaded_2b.json()["rows"] == 1

    unknown = client.get("/api/v1/snapshots/template/ims")
    assert unknown.status_code == 400
    assert unknown.json()["error"]["code"] == "bad_request"
