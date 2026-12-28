"""Tests for the FastAPI skeleton: health, error envelope, request id, redaction."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from taxrecon import __version__
from taxrecon.api.errors import TaxReconError
from taxrecon.config import get_settings
from taxrecon.main import app, create_app
from taxrecon.obs.logging import JsonFormatter, redact


def test_health() -> None:
    with TestClient(app) as client:
        r = client.get("/api/v1/health")
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "ok"
        assert body["version"]
        assert body["edition"] in {"self_host", "hosted"}


def test_request_id_echoed_and_generated() -> None:
    with TestClient(app) as client:
        r = client.get("/api/v1/health", headers={"X-Request-Id": "req-abc-123"})
        assert r.headers["X-Request-Id"] == "req-abc-123"
        r2 = client.get("/api/v1/health")
        assert r2.headers["X-Request-Id"]


def test_unknown_route_returns_error_envelope() -> None:
    with TestClient(app, raise_server_exceptions=False) as client:
        r = client.get("/api/v1/does-not-exist")
        assert r.status_code == 404
        assert "request_id" in r.json().get("error", {})


def test_domain_error_envelope() -> None:
    @app.get("/api/v1/_boom")
    def boom() -> None:
        raise TaxReconError("boom happened", details={"k": 1})

    with TestClient(app) as client:
        r = client.get("/api/v1/_boom")
        assert r.status_code == 400
        err = r.json()["error"]
        assert err["code"] == "bad_request"
        assert err["message"] == "boom happened"
        assert err["details"] == {"k": 1}
        assert err["request_id"]


def test_redaction_of_secret_keys() -> None:
    payload = {
        "authorization": "Bearer x",
        "api_key": "sk-123",
        "nested": {"PASSWORD": "hush", "ok": 1, "list": [{"token": "t"}]},
    }
    out = redact(payload)
    assert out == {
        "authorization": "***",
        "api_key": "***",
        "nested": {"PASSWORD": "***", "ok": 1, "list": [{"token": "***"}]},
    }


def test_log_line_is_json_and_redacted() -> None:
    rec = logging.LogRecord("t", logging.INFO, __file__, 1, "hello", None, None)
    rec.ctx = {"api_key": "sk-planted-secret", "route": "/x"}  # type: ignore[attr-defined]
    parsed = json.loads(JsonFormatter().format(rec))
    assert parsed["api_key"] == "***"
    assert "sk-planted-secret" not in json.dumps(parsed)
    assert parsed["route"] == "/x"
    assert parsed["request_id"] == "-"


def test_health_has_revision_and_security_headers() -> None:
    with TestClient(app) as client:
        r = client.get("/api/v1/health")
        assert r.json()["revision"]
        csp = r.headers["Content-Security-Policy"]
        assert "default-src 'self'" in csp and "script-src 'self'" in csp
        assert r.headers["X-Content-Type-Options"] == "nosniff"
        assert "Strict-Transport-Security" not in r.headers


def test_ready_reports_migrated_database(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TAXRECON_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.delenv("TAXRECON_DATABASE_URL", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    get_settings.cache_clear()
    try:
        with TestClient(app) as client:
            r = client.get("/api/v1/ready")
            assert r.status_code == 200
            assert r.json() == {"status": "ready", "version": __version__}
    finally:
        get_settings.cache_clear()


def test_spa_fallback_serves_index_and_assets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text('<div id="root"></div>', encoding="utf-8")
    (dist / "assets" / "index-abc123.js").write_text("console.log('ok');\n", encoding="utf-8")
    monkeypatch.setenv("TAXRECON_FRONTEND_DIST", str(dist))
    get_settings.cache_clear()
    try:
        with TestClient(create_app()) as client:
            for path in ("/", "/demo", "/demo/exceptions/abc"):
                r = client.get(path)
                assert r.status_code == 200, path
                assert r.headers["content-type"].startswith("text/html"), path
                assert 'id="root"' in r.text
            asset = client.get("/assets/index-abc123.js")
            assert asset.status_code == 200
            assert asset.headers["content-type"].startswith("text/javascript")
            assert "immutable" in asset.headers["cache-control"]
            missing = client.get("/assets/missing.js")
            assert missing.status_code == 404
            api_404 = client.get("/api/v1/does-not-exist")
            assert api_404.status_code == 404
    finally:
        get_settings.cache_clear()
