from fastapi import FastAPI
from fastapi.testclient import TestClient

from pvse.api.middleware.auth import APIKeyMiddleware
from pvse.api.middleware.rate_limit import RateLimitMiddleware


def _app(limit: int) -> FastAPI:
    app = FastAPI()

    @app.get("/ping")
    def ping():
        return {"ok": True}

    app.add_middleware(RateLimitMiddleware, requests_per_minute=limit)
    app.add_middleware(APIKeyMiddleware)
    return app


def test_local_owner_is_not_rate_limited(monkeypatch):
    import pvse.config as config

    monkeypatch.delenv("PVSE_API_KEY", raising=False)
    config.reset_settings()
    try:
        client = TestClient(_app(2))
        for _ in range(5):
            assert client.get("/ping").status_code == 200
    finally:
        config.reset_settings()


def test_keyed_caller_is_rate_limited(monkeypatch):
    import pvse.config as config

    monkeypatch.setenv("PVSE_API_KEY", "secret")
    config.reset_settings()
    try:
        client = TestClient(_app(2))
        headers = {"X-API-Key": "secret"}
        assert client.get("/ping", headers=headers).status_code == 200
        assert client.get("/ping", headers=headers).status_code == 200
        assert client.get("/ping", headers=headers).status_code == 429
    finally:
        config.reset_settings()
