"""Integration: connect a key over real HTTP, route tasks, and call the model end to end."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from pvse.production import model_router, providers


class _StubModel:
    """Loopback OpenAI-compatible server standing in for a provider endpoint."""

    def __init__(self):
        self.requests: list[tuple[str, str, dict | None]] = []
        stub = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _send(self, payload, status=200):
                body = json.dumps(payload).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                stub.requests.append(("GET", self.path, dict(self.headers)))
                if self.path.endswith("/models"):
                    self._send({"data": [{"id": "deepseek-r1"}]})
                else:
                    self._send({"error": "not found"}, 404)

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length) or b"{}")
                stub.requests.append(("POST", self.path, body))
                if self.path.endswith("/chat/completions"):
                    reply = json.dumps({"ok": True, "echo_model": body.get("model")})
                    self._send({"choices": [{"message": {"content": reply}}]})
                else:
                    self._send({"error": "not found"}, 404)

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.base_url = f"http://127.0.0.1:{self.server.server_port}/v1"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.server.shutdown()
        self.server.server_close()


def _isolate(monkeypatch, tmp_path):
    for preset in providers.PROVIDER_PRESETS.values():
        for name in preset["env_vars"]:
            monkeypatch.delenv(name, raising=False)
        model_env = preset.get("model_env")
        if model_env:
            monkeypatch.delenv(model_env, raising=False)
    for name in (
        "PVSE_OLLAMA_URL",
        "OLLAMA_HOST",
        "OLLAMA_MODELS",
        "PVSE_OLLAMA_MODEL",
        "PVSE_LLM_BASE_URL",
        "PVSE_LLM_MODEL",
        "PVSE_LLM_API_KEY",
        "PVSE_LMSTUDIO_URL",
        "PVSE_LLAMACPP_URL",
        "PVSE_LOCAL_ROUTER_URL",
        "PVSE_MODEL_DIRS",
        "PVSE_PROVIDER_MODELS",
        "PVSE_PROVIDER_POOL",
        "PVSE_MODEL_ROUTES",
        "PVSE_API_KEY",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("PVSE_PROVIDER_CONNECTION", str(tmp_path / "connection.json"))
    monkeypatch.setenv("PVSE_MODEL_ROUTES", str(tmp_path / "model_routes.json"))
    monkeypatch.setenv("PVSE_PROVIDER_SETUP_DIR", str(tmp_path / "setup"))
    monkeypatch.setenv("PVSE_DATA_DIR", str(tmp_path / "data"))


def test_connect_batch_routes_tasks_and_calls_model_over_http(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    monkeypatch.setattr(providers, "_ollama_provider", lambda: None)
    monkeypatch.setattr(providers, "_other_local_providers", lambda: [])

    import pvse.config as config
    import pvse.api.routes.providers as provider_routes
    from fastapi.testclient import TestClient
    from pvse.api.main import create_app
    from pvse.production import model_setup

    monkeypatch.setenv("PVSE_APP_ENV", "testing")
    config.reset_settings()
    monkeypatch.setattr(model_setup, "list_installs", lambda: [])
    monkeypatch.setattr(provider_routes, "list_provider_models", lambda *args, **kwargs: {"models": []})
    try:
        with _StubModel() as stub:
            client = TestClient(create_app())
            response = client.post(
                "/api/v1/providers/connect-batch",
                json={
                    "keys": [
                        {
                            "provider": "custom",
                            "base_url": stub.base_url,
                            "model": "deepseek-r1",
                            "api_key": "test-secret-key",
                        }
                    ]
                },
            )
            assert response.status_code == 200, response.text
            body = response.json()
            assert body["results"][0]["ok"] is True
            assert "test-secret-key" not in response.text
            assert [item["provider"] for item in body["state"]["connections"]] == ["custom"]
            assert body["state"]["routing"]["tasks"][1]["provider"] == "custom"
            assert stub.requests[0][0] == "GET" and stub.requests[0][1] == "/v1/models"
            assert stub.requests[0][2]["Authorization"] == "Bearer test-secret-key"
            saved = json.loads((tmp_path / "connection.json").read_text())
            assert saved["provider"] == "custom" and saved["model"] == "deepseek-r1"
            assert (tmp_path / "connection.json").stat().st_mode & 0o777 == 0o600

            routed = client.post(
                "/api/v1/providers/routing",
                json={"task": "building_plan", "provider": "custom", "model": "deepseek-r1"},
            )
            assert routed.status_code == 200, routed.text
            manual = next(row for row in routed.json()["tasks"] if row["task"] == "building_plan")
            assert manual["source"] == "manual" and manual["provider"] == "custom"

            plan = client.post(
                "/api/v1/providers/routing/plan",
                json={"tasks": ["building_plan", "character_plan", "vector_plan"]},
            )
            assert plan.status_code == 200
            assert [row["provider"] for row in plan.json()["plan"]] == ["custom", "custom", "custom"]

            active = providers.detect_text_providers(authenticated=True)
            assert any(provider.id == "custom" and provider.model == "deepseek-r1" for provider in active)
            caller = model_router.RoutedLLM(active).for_task("building_plan")
            reply = caller("You plan buildings.", "Plan a two-storey house.", 10.0)
            assert json.loads(reply)["echo_model"] == "deepseek-r1"
            assert caller.last_provider == "custom" and caller.last_model == "deepseek-r1"
            chat_calls = [request for request in stub.requests if request[0] == "POST"]
            assert len(chat_calls) == 1 and chat_calls[0][1] == "/v1/chat/completions"
            assert chat_calls[0][2]["model"] == "deepseek-r1"
            assert chat_calls[0][2]["messages"][0]["content"] == "You plan buildings."

            removed = client.post("/api/v1/providers/setup/disconnect", json={"provider": "custom"})
            assert removed.status_code == 200 and removed.json()["removed"] is True
            assert removed.json()["connections"] == []
            assert not any(provider.id == "custom" for provider in providers.detect_text_providers(True))
    finally:
        config.reset_settings()
