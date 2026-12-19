import base64
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

import api
from agent import read_model
from agent.persistence import sqlite as sqlite_store


def auth_header(username, password):
    token = base64.b64encode(f"{username}:{password}".encode("utf-8")).decode("ascii")
    return {"Authorization": f"Basic {token}"}


def _configure_temp_db(monkeypatch, tmp_path):
    db_path = tmp_path / "demo_access.sqlite3"
    monkeypatch.setenv("CVI_PERSISTENCE_BACKEND", "sqlite")
    monkeypatch.setenv("CVI_READ_MODEL_DB", str(db_path))
    # reset sqlite singleton/config
    sqlite_store._database_path = None
    read_model.configure(db_path)
    read_model.apply_migrations(db_path)
    return db_path


def _session_payload():
    return {
        "company_id": "acme",
        "company_name": "Acme",
        "product_id": "widget",
        "product_name": "Widget",
        "product_category": "software",
        "research_goal": "Understand onboarding friction",
    }


def test_demo_researcher_access_disabled_by_default(monkeypatch, tmp_path):
    _configure_temp_db(monkeypatch, tmp_path)
    monkeypatch.delenv("CVI_DEMO_RESEARCHER_ACCESS_ENABLED", raising=False)
    client = TestClient(api.app)
    res = client.post("/demo/researcher-access")
    assert res.status_code == 404


def test_demo_researcher_access_one_interview_then_expires(monkeypatch, tmp_path):
    _configure_temp_db(monkeypatch, tmp_path)
    monkeypatch.setenv("CVI_DEMO_RESEARCHER_ACCESS_ENABLED", "1")
    monkeypatch.setenv("CVI_DEMO_RESEARCHER_TTL_MINUTES", "30")
    monkeypatch.setenv("CVI_DEMO_RESEARCHER_MAX_SESSIONS", "1")
    monkeypatch.delenv("RESEARCHER_ACCESS_CODE", raising=False)
    monkeypatch.delenv("CVI_RESEARCHER_ACCOUNTS", raising=False)

    client = TestClient(api.app)

    # issue demo creds
    issued = client.post("/demo/researcher-access")
    assert issued.status_code == 201
    body = issued.json()
    assert body["username"].startswith("demo_")
    assert body["password"]
    assert body["max_sessions"] == 1
    headers = auth_header(body["username"], body["password"])

    # can access researcher sessions endpoint
    sessions = client.get("/researcher/sessions", headers=headers)
    assert sessions.status_code == 200

    # can create one session
    created = client.post("/sessions", json=_session_payload(), headers=headers)
    assert created.status_code == 201
    session_id = created.json()["session_id"]
    assert session_id

    # second create is blocked (consumed)
    blocked = client.post("/sessions", json=_session_payload(), headers=headers)
    assert blocked.status_code == 403
    assert "already used" in blocked.json()["detail"].lower() or "expired" in blocked.json()["detail"].lower()

    # consumed creds may still be valid during grace period for read access
    sessions_after = client.get("/researcher/sessions", headers=headers)
    assert sessions_after.status_code == 200
    assert any(s["session_id"] == session_id for s in sessions_after.json().get("sessions", []))

    # after grace/expiry, auth fails
    account = read_model.get_demo_researcher_account(body["username"])
    assert account is not None
    past = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat(timespec="milliseconds")
    # force expire
    from agent.persistence import sqlite as sqlite_store
    with sqlite_store._connect() as conn:
        conn.execute("UPDATE demo_researcher_accounts SET expires_at=?, consumed_at=? WHERE username=?", (past, past, body["username"]))
    denied = client.get("/researcher/sessions", headers=headers)
    assert denied.status_code == 401


def test_demo_researcher_page_is_public_when_demo_enabled(monkeypatch, tmp_path):
    _configure_temp_db(monkeypatch, tmp_path)
    monkeypatch.setenv("CVI_DEMO_RESEARCHER_ACCESS_ENABLED", "1")
    monkeypatch.delenv("RESEARCHER_ACCESS_CODE", raising=False)
    client = TestClient(api.app)
    res = client.get("/researcher")
    assert res.status_code == 200
