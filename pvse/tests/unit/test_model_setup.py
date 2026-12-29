"""Tests for local model discovery, environment keys and the setup assistant."""

from __future__ import annotations

import json
import time

import pytest

from pvse.production import model_setup, providers


class _Resp:
    def __init__(self, data, status_code=200, headers=None):
        self._data = data
        self.status_code = status_code
        self.headers = headers or {}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def json(self):
        return self._data


def _isolate(monkeypatch, tmp_path):
    for preset in providers.PROVIDER_PRESETS.values():
        for name in preset["env_vars"]:
            monkeypatch.delenv(name, raising=False)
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
        "PVSE_API_KEY",
    ):
        monkeypatch.delenv(name, raising=False)
    for preset in providers.PROVIDER_PRESETS.values():
        model_env = preset.get("model_env")
        if model_env:
            monkeypatch.delenv(model_env, raising=False)
    monkeypatch.setenv("PVSE_PROVIDER_CONNECTION", str(tmp_path / "connection.json"))
    monkeypatch.setenv("PVSE_PROVIDER_SETUP_DIR", str(tmp_path / "setup"))
    monkeypatch.setenv("PVSE_DATA_DIR", str(tmp_path / "data"))


def _empty_discovery(runtimes=None, model_files=None):
    runtimes = runtimes if runtimes is not None else []
    return {
        "runtimes": runtimes,
        "binaries": {},
        "model_files": model_files or [],
        "runtime_install": model_setup.install_instructions(),
        "ollama_ready": any(r["id"] == "ollama" and (r["running"] or r.get("binary")) for r in runtimes),
    }


def test_presets_include_free_routers_and_never_expose_key_values(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    monkeypatch.setenv("UNOROUTER_API_KEY", "uno-secret-value")
    rows = {row["id"]: row for row in providers.public_presets()}
    for provider_id in ("unorouter", "openrouter", "groq", "gemini", "cerebras", "mistral"):
        assert provider_id in rows
        assert rows[provider_id]["free"] is True
    assert rows["unorouter"]["kind"] == "router"
    assert rows["unorouter"]["env_present"] is True
    assert rows["unorouter"]["env_name"] == "UNOROUTER_API_KEY"
    assert "uno-secret-value" not in json.dumps(rows)
    assert rows["omnirouter"]["base_url"] == "https://omnirouter.app/api/v1"
    assert rows["omnirouter"]["kind"] == "router"
    assert rows["omnirouter"]["free"] is False
    assert rows["omnirouter"]["default_model"] == "openai/gpt-6-luna"


def test_env_keys_are_detected_for_authenticated_callers(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    monkeypatch.setattr(providers, "_ollama_provider", lambda: None)
    monkeypatch.setattr(providers, "_other_local_providers", lambda: [])
    monkeypatch.setenv("OPENROUTER_API_KEY", "or-key")
    monkeypatch.setenv("OMNIROUTER_API_KEY", "omni-key")
    assert providers.detect_text_providers() == []
    found = {provider.id: provider for provider in providers.detect_text_providers(authenticated=True)}
    assert found["openrouter"].base_url == "https://openrouter.ai/api/v1"
    assert found["openrouter"].model == "openrouter/free"
    assert found["omnirouter"].base_url == "https://omnirouter.app/api/v1"
    assert found["omnirouter"].api_key == "omni-key"
    assert found["omnirouter"].model == "openai/gpt-6-luna"


def test_local_runtime_discovery_lists_models_and_builds_local_providers(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)

    def fake_get(url, headers=None, timeout=None):
        if url == "http://127.0.0.1:11434/api/tags":
            return _Resp(
                {
                    "models": [
                        {"name": "qwen2.5:3b", "size": 2_000_000_000},
                        {
                            "name": "nomic-embed-text:latest",
                            "size": 274_000_000,
                            "capabilities": ["embedding"],
                        },
                    ]
                }
            )
        if url == "http://127.0.0.1:1234/v1/models":
            return _Resp({"data": [{"id": "qwen2.5-7b-instruct"}, {"id": "text-embedding-nomic"}]})
        raise RuntimeError("connection refused")

    monkeypatch.setattr(providers.httpx, "get", fake_get)
    runtimes = {runtime["id"]: runtime for runtime in providers.discover_local_runtimes(timeout=0.1)}
    ollama = runtimes["ollama"]
    assert ollama["running"] is True
    assert [model["name"] for model in ollama["models"]] == ["qwen2.5:3b", "nomic-embed-text:latest"]
    assert ollama["models"][0]["usable"] is True
    assert ollama["models"][1]["usable"] is False
    lmstudio = runtimes["lmstudio"]
    assert lmstudio["running"] is True
    assert [model["name"] for model in lmstudio["models"]] == ["qwen2.5-7b-instruct", "text-embedding-nomic"]
    assert lmstudio["models"][1]["usable"] is False
    assert runtimes["llamacpp"]["running"] is False

    found = {provider.id: provider for provider in providers.detect_text_providers()}
    assert found["ollama"].model == "qwen2.5:3b"
    assert found["lmstudio"].kind == "local"
    assert found["lmstudio"].base_url == "http://127.0.0.1:1234/v1"
    assert found["lmstudio"].model == "qwen2.5-7b-instruct"


def test_local_probes_fall_back_when_proxy_environment_is_malformed(monkeypatch):
    def fake_get(url, **kwargs):
        if kwargs.get("trust_env") is False:
            return _Resp({"data": [{"id": "qwen2.5-3b"}]})
        raise providers.httpx.InvalidURL("Invalid port: ':1]'")

    monkeypatch.setattr(providers.httpx, "get", fake_get)
    runtimes = {runtime["id"]: runtime for runtime in providers.discover_local_runtimes(timeout=0.1)}
    assert runtimes["llamacpp"]["running"] is True
    assert runtimes["llamacpp"]["base_url"] == "http://127.0.0.1:8080/v1"
    assert runtimes["llamacpp"]["models"][0]["name"] == "qwen2.5-3b"


def test_chat_json_retries_rate_limit_and_sends_provider_headers(monkeypatch):
    calls = []

    class FakeClient:
        def __init__(self, timeout):
            self.timeout = timeout

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, headers, json):
            calls.append((url, headers, json))
            if len(calls) == 1:
                return _Resp({"error": "rate limited"}, status_code=429, headers={"Retry-After": "0"})
            return _Resp({"choices": [{"message": {"content": '{"ok": true}'}}]})

    monkeypatch.setattr(providers.httpx, "Client", FakeClient)
    monkeypatch.setattr(providers.time, "sleep", lambda seconds: None)
    provider = providers.TextProvider(
        id="anthropic",
        label="Anthropic",
        kind="cloud",
        base_url="https://api.anthropic.com/v1",
        model="claude-haiku-4-5",
        api_key="sk-ant-test",
    )
    assert providers.chat_json(provider, "sys", "usr") == '{"ok": true}'
    assert len(calls) == 2
    assert calls[0][1]["x-api-key"] == "sk-ant-test"
    assert calls[0][1]["anthropic-version"] == "2023-06-01"
    assert calls[1][2]["max_tokens"] == 2048


def test_verify_connection_uses_router_base_url(monkeypatch):
    seen = {}

    def fake_get(url, headers, timeout):
        seen.update(url=url, headers=headers)
        return _Resp({"data": []})

    monkeypatch.setattr(providers.httpx, "get", fake_get)
    connection = providers.verify_connection("unorouter", "sk-uno-test", model="gpt-oss-120b:free")
    assert seen["url"] == "https://api.unorouter.com/v1/models"
    assert seen["headers"]["Authorization"] == "Bearer sk-uno-test"
    assert connection["provider"] == "unorouter"
    assert connection["model"] == "gpt-oss-120b:free"


class _FakePostResponse:
    def __init__(self, status_code):
        self.status_code = status_code


class _FakeClient:
    def __init__(self, status_code, calls):
        self.status_code = status_code
        self.calls = calls

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def post(self, url, headers=None, json=None):
        self.calls.append({"url": url, "headers": headers, "json": json})
        return _FakePostResponse(self.status_code)


def _omnirouter_listing(monkeypatch, *ids):
    listing = _Resp({"data": [{"id": model_id} for model_id in ids]})
    monkeypatch.setattr(providers, "http_get", lambda url, headers=None, timeout=10.0: listing)


def test_omnirouter_verify_resolves_live_model_and_probes_key(monkeypatch):
    _omnirouter_listing(monkeypatch, "openai/gpt-6-luna", "XenApi/deepseek/deepseek-v4.1-flash")
    calls = []
    monkeypatch.setattr(providers, "_http_client", lambda timeout: _FakeClient(200, calls))
    connection = providers.verify_connection("omnirouter", "omni-test-value", model="auto")
    assert connection["provider"] == "omnirouter"
    assert connection["model"] == "openai/gpt-6-luna"
    assert calls[0]["url"] == "https://omnirouter.app/api/v1/chat/completions"
    assert calls[0]["headers"]["Authorization"] == "Bearer omni-test-value"
    assert calls[0]["json"] == {
        "model": "openai/gpt-6-luna",
        "messages": [{"role": "user", "content": "ping"}],
        "max_tokens": 1,
    }

    calls.clear()
    explicit = providers.verify_connection("omnirouter", "omni-test-value", model="XenApi/deepseek/deepseek-v4.1-flash")
    assert explicit["model"] == "XenApi/deepseek/deepseek-v4.1-flash"
    assert calls[0]["json"]["model"] == "XenApi/deepseek/deepseek-v4.1-flash"


def test_omnirouter_verify_falls_back_to_listed_model(monkeypatch):
    _omnirouter_listing(monkeypatch, "crow/first-model")
    calls = []
    monkeypatch.setattr(providers, "_http_client", lambda timeout: _FakeClient(200, calls))
    connection = providers.verify_connection("omnirouter", "omni-test-value", model="unknown/model")
    assert connection["model"] == "crow/first-model"
    assert calls[0]["json"]["model"] == "crow/first-model"


@pytest.mark.parametrize(("status", "fragment"), [(401, "rejected"), (402, "no credit"), (500, "HTTP 500")])
def test_omnirouter_verify_rejects_bad_key_or_empty_balance(monkeypatch, status, fragment):
    _omnirouter_listing(monkeypatch, "openai/gpt-6-luna")
    monkeypatch.setattr(providers, "_http_client", lambda timeout: _FakeClient(status, []))
    with pytest.raises(ValueError) as excinfo:
        providers.verify_connection("omnirouter", "omni-bad-eval-value")
    assert fragment in str(excinfo.value)
    assert "omni-bad-eval-value" not in str(excinfo.value)


def test_setup_questions_cover_routers_env_keys_and_local_install(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    monkeypatch.setattr(providers, "detect_text_providers", lambda authenticated=False: [])
    monkeypatch.setattr(model_setup, "list_installs", lambda: [])
    monkeypatch.setattr(model_setup, "discover_local_environment", lambda: _empty_discovery())

    state = model_setup.build_setup_state(authenticated=False, local_owner=True)
    assert state["needs_setup"] is True
    assert state["questions"][0]["kind"] == "install_runtime"
    router_questions = [q for q in state["questions"] if q["kind"] == "connect_router"]
    assert router_questions[0]["provider"]["id"] == "unorouter"
    assert {"openrouter", "groq"} <= {q["provider"]["id"] for q in router_questions}
    assert any(q["kind"] == "connect_key" and q["provider"]["id"] == "openai" for q in state["questions"])
    omnirouter_question = next(q for q in state["questions"] if q["id"] == "connect:omnirouter")
    assert omnirouter_question["kind"] == "connect_key"
    assert omnirouter_question["model"] == "openai/gpt-6-luna"
    assert "Pay per token" in omnirouter_question["detail"]
    assert not any(q["kind"] == "enable_env" for q in state["questions"])

    monkeypatch.setenv("UNOROUTER_API_KEY", "uno-secret-value")
    runtimes = [
        {
            "id": "ollama",
            "label": "Ollama",
            "protocol": "ollama",
            "base_url": "http://127.0.0.1:11434",
            "running": True,
            "models": [{"name": "qwen2.5:3b", "size_bytes": 2_000_000_000, "usable": True}],
            "binary": "/usr/bin/ollama",
            "install_url": "https://ollama.com/download",
        }
    ]
    monkeypatch.setattr(model_setup, "discover_local_environment", lambda: _empty_discovery(runtimes=runtimes))
    state = model_setup.build_setup_state(authenticated=False, local_owner=True)
    kinds = [q["kind"] for q in state["questions"]]
    assert kinds[0] == "use_local"
    assert state["questions"][0]["model"] == "qwen2.5:3b"
    assert "install_model" in kinds
    install_question = next(q for q in state["questions"] if q["id"] == "install_model:ollama")
    assert any(option["id"] == model_setup.LOCAL_MODEL_CATALOG[0]["id"] for option in install_question["options"])
    recommended = [q for q in state["questions"] if q["id"].startswith("install_recommended:")]
    assert recommended and all(q["kind"] == "install_model" for q in recommended)
    env_question = next(q for q in state["questions"] if q["kind"] == "enable_env")
    assert env_question["provider"]["id"] == "unorouter"
    assert env_question["env_var"] == "UNOROUTER_API_KEY"
    assert "uno-secret-value" not in json.dumps(state)
    assert not any(
        q["kind"] == "connect_router" and q["provider"]["id"] == "unorouter" for q in state["questions"]
    )
    question_ids = [q["id"] for q in state["questions"]]
    assert len(question_ids) == len(set(question_ids))
    assert not any(q["kind"] == "connect_key" and q["provider"]["free"] for q in state["questions"])


def test_setup_api_local_mode_flow(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    import pvse.config as config
    import pvse.api.routes.providers as provider_routes
    from fastapi.testclient import TestClient
    from pvse.api.main import create_app

    monkeypatch.setenv("PVSE_APP_ENV", "testing")
    config.reset_settings()
    monkeypatch.setattr(providers, "_ollama_provider", lambda: None)
    monkeypatch.setattr(providers, "_other_local_providers", lambda: [])
    monkeypatch.setattr(model_setup, "discover_local_environment", lambda: _empty_discovery())
    monkeypatch.setattr(model_setup, "list_installs", lambda: [])

    def fake_verify(provider_id, api_key, base_url=None, model=None):
        return {
            "provider": provider_id,
            "label": providers.PROVIDER_PRESETS[provider_id]["label"],
            "base_url": providers.PROVIDER_PRESETS[provider_id]["base_url"],
            "model": model or providers.PROVIDER_PRESETS[provider_id]["model"],
            "api_key": api_key,
        }

    monkeypatch.setattr(provider_routes, "verify_connection", fake_verify)
    try:
        # No PVSE key and no request headers: loopback is the local owner.
        client = TestClient(create_app())

        response = client.get("/api/v1/providers/setup")
        assert response.status_code == 200
        body = response.json()
        assert body["needs_setup"] is True
        assert body["local_mode"] is True
        assert body["authenticated"] is True
        assert any(q["kind"] == "connect_router" and q["provider"]["id"] == "unorouter" for q in body["questions"])
        assert any(q["kind"] == "install_runtime" for q in body["questions"])

        response = client.post(
            "/api/v1/providers/setup/connect",
            json={"provider": "llamacpp", "base_url": "http://127.0.0.1:8089/v1", "model": "qwen2.5-3b"},
        )
        assert response.status_code == 200, response.text
        providers_response = client.get("/api/v1/providers").json()
        assert providers_response["active"] == "llamacpp"
        assert providers_response["providers"][0]["kind"] == "local"
        # The local model selection is already active, so the setup prompt goes away.
        setup_after = client.get("/api/v1/providers/setup").json()
        assert setup_after["needs_setup"] is False
        assert not any(q["kind"] == "use_local" for q in setup_after["questions"])

        response = client.post("/api/v1/providers/setup/disconnect")
        assert response.status_code == 200 and response.json()["removed"] is True

        response = client.post(
            "/api/v1/providers/setup/connect",
            json={"provider": "unorouter", "api_key": "sk-uno-local-secret"},
        )
        assert response.status_code == 200, response.text
        assert "sk-uno-local-secret" not in response.text
        saved = json.loads((tmp_path / "connection.json").read_text())
        assert saved["local_consent"] is True
        providers_response = client.get("/api/v1/providers")
        assert providers_response.json()["active"] == "unorouter"
        assert "sk-uno-local-secret" not in providers_response.text

        # The direct connect endpoint is available to the local owner as well.
        direct = client.post(
            "/api/v1/providers/connect",
            json={"provider": "unorouter", "api_key": "sk-uno-local-secret"},
        )
        assert direct.status_code == 200, direct.text
        assert "sk-uno-local-secret" not in direct.text

        # Other machines are refused while no owner key is configured.
        external = TestClient(create_app(), client=("203.0.113.7", 1234))
        assert external.get("/api/v1/providers/setup").status_code == 401
        assert external.get("/api/v1/providers/setup", headers={"X-API-Key": "local"}).status_code == 401
        assert (
            external.post(
                "/api/v1/providers/setup/connect",
                json={"provider": "unorouter", "api_key": "sk-uno-local-secret"},
            ).status_code
            == 401
        )

        client.post("/api/v1/providers/setup/disconnect")
    finally:
        config.reset_settings()


def test_setup_connect_use_env_never_returns_key(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    import pvse.config as config
    import pvse.api.routes.providers as provider_routes
    from fastapi.testclient import TestClient
    from pvse.api.main import create_app

    monkeypatch.setenv("PVSE_APP_ENV", "testing")
    config.reset_settings()
    monkeypatch.setenv("GROQ_API_KEY", "gsk-from-env-secret")
    monkeypatch.setattr(providers, "_ollama_provider", lambda: None)
    monkeypatch.setattr(providers, "_other_local_providers", lambda: [])
    monkeypatch.setattr(model_setup, "discover_local_environment", lambda: _empty_discovery())
    monkeypatch.setattr(model_setup, "list_installs", lambda: [])

    def fake_verify(provider_id, api_key, base_url=None, model=None):
        assert provider_id == "groq" and api_key == "gsk-from-env-secret"
        return {
            "provider": "groq",
            "label": "Groq",
            "base_url": "https://api.groq.com/openai/v1",
            "model": "llama-3.3-70b-versatile",
            "api_key": api_key,
        }

    monkeypatch.setattr(provider_routes, "verify_connection", fake_verify)
    try:
        client = TestClient(create_app())
        # In local mode an environment key is detected and active without any setup step.
        state = client.get("/api/v1/providers/setup").json()
        assert state["needs_setup"] is False
        assert [p["id"] for p in state["providers"]] == ["groq"]
        assert not any((q.get("provider") or {}).get("id") == "groq" for q in state["questions"])
        assert "gsk-from-env-secret" not in json.dumps(state)
        active = client.get("/api/v1/providers").json()
        assert active["active"] == "groq"
        assert "gsk-from-env-secret" not in json.dumps(active)

        response = client.post(
            "/api/v1/providers/setup/connect",
            json={"provider": "groq", "use_env": True},
        )
        assert response.status_code == 200, response.text
        assert "gsk-from-env-secret" not in response.text

        missing = client.post(
            "/api/v1/providers/setup/connect",
            json={"provider": "openrouter", "use_env": True},
        )
        assert missing.status_code == 400
        assert "OPENROUTER_API_KEY" in missing.json()["detail"]
        client.post("/api/v1/providers/setup/disconnect")
    finally:
        config.reset_settings()


def test_omnirouter_env_key_active_without_pvse_key(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    import pvse.config as config
    from fastapi.testclient import TestClient
    from pvse.api.main import create_app

    monkeypatch.setenv("PVSE_APP_ENV", "testing")
    config.reset_settings()
    env_value = "omnirouter-test-env-value"
    monkeypatch.setenv("OMNIROUTER_API_KEY", env_value)
    monkeypatch.setattr(providers, "_ollama_provider", lambda: None)
    monkeypatch.setattr(providers, "_other_local_providers", lambda: [])
    monkeypatch.setattr(model_setup, "discover_local_environment", lambda: _empty_discovery())
    monkeypatch.setattr(model_setup, "list_installs", lambda: [])

    try:
        client = TestClient(create_app())
        providers_response = client.get("/api/v1/providers")
        assert providers_response.status_code == 200
        body = providers_response.json()
        assert body["active"] == "omnirouter"
        assert body["authenticated"] is True
        assert body["connection"] == {"connected": False}
        assert env_value not in providers_response.text
        setup = client.get("/api/v1/providers/setup").json()
        assert setup["needs_setup"] is False
        assert setup["local_mode"] is True
        assert [p["id"] for p in setup["providers"]] == ["omnirouter"]
        assert not any(
            q["kind"] in {"connect_router", "enable_env"} and (q.get("provider") or {}).get("id") == "omnirouter"
            for q in setup["questions"]
        )
        assert env_value not in json.dumps(setup)
        assert TestClient(create_app(), client=("203.0.113.7", 1234)).get("/api/v1/providers").status_code == 401
    finally:
        config.reset_settings()


def test_ollama_host_env_and_installed_manifests(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    models_dir = tmp_path / "ollama-models"
    manifest = models_dir / "manifests" / "registry.ollama.ai" / "library" / "qwen2.5" / "3b"
    manifest.parent.mkdir(parents=True)
    manifest.write_text(json.dumps({"layers": [{"size": 1000}, {"size": 2000}]}), encoding="utf-8")
    embed = models_dir / "manifests" / "registry.ollama.ai" / "library" / "nomic-embed-text" / "latest"
    embed.parent.mkdir(parents=True)
    embed.write_text("{}", encoding="utf-8")
    monkeypatch.setenv("OLLAMA_MODELS", str(models_dir))
    monkeypatch.setenv("OLLAMA_HOST", "0.0.0.0:11500")

    def fake_get(url, headers=None, timeout=None):
        if url == "http://127.0.0.1:11500/api/tags":
            return _Resp({"models": [{"name": "qwen2.5:3b", "size": 3000}]})
        raise RuntimeError("connection refused")

    monkeypatch.setattr(providers.httpx, "get", fake_get)
    assert providers.ollama_base() == "http://127.0.0.1:11500"
    offline = {item["name"]: item for item in providers.installed_ollama_models()}
    assert offline["qwen2.5:3b"]["size_bytes"] == 3000
    assert offline["qwen2.5:3b"]["usable"] is True
    assert offline["nomic-embed-text:latest"]["usable"] is False

    runtimes = {runtime["id"]: runtime for runtime in providers.discover_local_runtimes(timeout=0.1)}
    assert runtimes["ollama"]["running"] is True
    assert runtimes["ollama"]["base_url"] == "http://127.0.0.1:11500"
    found = {provider.id: provider for provider in providers.detect_text_providers()}
    assert found["ollama"].base_url == "http://127.0.0.1:11500/v1"
    assert found["ollama"].model == "qwen2.5:3b"


def test_ollama_installed_models_visible_when_service_is_stopped(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    models_dir = tmp_path / "ollama-models"
    manifest = models_dir / "manifests" / "registry.ollama.ai" / "library" / "llama3.2" / "3b"
    manifest.parent.mkdir(parents=True)
    manifest.write_text(json.dumps({"layers": [{"size": 4000}]}), encoding="utf-8")
    monkeypatch.setenv("OLLAMA_MODELS", str(models_dir))
    monkeypatch.setenv("OLLAMA_HOST", "127.0.0.1:11501")

    def fake_get(url, headers=None, timeout=None):
        raise RuntimeError("connection refused")

    monkeypatch.setattr(providers.httpx, "get", fake_get)
    monkeypatch.setattr(providers, "runtime_binary", lambda name: "/usr/bin/ollama" if name == "ollama" else None)
    monkeypatch.setattr(providers, "scan_model_files", lambda: [])
    monkeypatch.setattr(model_setup, "list_installs", lambda: [])

    runtimes = {runtime["id"]: runtime for runtime in providers.discover_local_runtimes(timeout=0.1)}
    ollama = runtimes["ollama"]
    assert ollama["running"] is False
    assert [model["name"] for model in ollama["models"]] == ["llama3.2:3b"]
    assert providers.detect_text_providers() == []

    state = model_setup.build_setup_state(authenticated=False, local_owner=True)
    assert state["needs_setup"] is True
    question_kinds = {question["kind"] for question in state["questions"]}
    assert "install_model" in question_kinds
    assert not any(question["kind"] == "use_local" for question in state["questions"])
    ollama_row = next(row for row in state["local"]["runtimes"] if row["id"] == "ollama")
    assert ollama_row["models"][0]["name"] == "llama3.2:3b"


def test_common_provider_env_key_aliases(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    monkeypatch.setenv("UNOROUTER_KEY", "uno-alias-key")
    monkeypatch.setenv("HUGGINGFACE_HUB_TOKEN", "hf-alias-key")
    monkeypatch.setenv("GOOGLE_GENAI_API_KEY", "gemini-alias-key")
    monkeypatch.setenv("OMNIROUTER_KEY", "omni-alias-key")
    rows = {row["id"]: row for row in providers.public_presets()}
    assert rows["unorouter"]["env_present"] is True
    assert rows["unorouter"]["env_name"] == "UNOROUTER_KEY"
    assert rows["huggingface"]["env_present"] is True
    assert rows["huggingface"]["env_name"] == "HUGGINGFACE_HUB_TOKEN"
    assert rows["gemini"]["env_present"] is True
    assert rows["gemini"]["env_name"] == "GOOGLE_GENAI_API_KEY"
    assert rows["omnirouter"]["env_present"] is True
    assert rows["omnirouter"]["env_name"] == "OMNIROUTER_KEY"
    monkeypatch.setattr(providers, "_ollama_provider", lambda: None)
    monkeypatch.setattr(providers, "_other_local_providers", lambda: [])
    found = {provider.id for provider in providers.detect_text_providers(authenticated=True)}
    assert {"unorouter", "huggingface", "gemini", "omnirouter"} <= found


def test_start_install_validates_and_runs_ollama_pull(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    with pytest.raises(model_setup.SetupError, match="valid model name"):
        model_setup.start_install("bad model; rm -rf /")
    monkeypatch.setattr(providers, "runtime_binary", lambda name: None)
    with pytest.raises(model_setup.SetupError, match="Ollama is not installed"):
        model_setup.start_install("qwen2.5:3b")

    seen = {}

    class FakeProcess:
        def __init__(self, argv, **kwargs):
            seen["argv"] = argv
            self.stdout = iter(["pulling manifest\n", "success\n"])

        def wait(self):
            return 0

    monkeypatch.setattr(providers, "runtime_binary", lambda name: "/usr/bin/ollama")
    monkeypatch.setattr(model_setup, "_ensure_ollama_daemon", lambda binary: None)
    monkeypatch.setattr(model_setup.subprocess, "Popen", FakeProcess)
    record = model_setup.start_install("qwen2.5:3b")
    assert record["status"] == "running"
    deadline = time.monotonic() + 3.0
    status = None
    while time.monotonic() < deadline:
        items = model_setup.list_installs()
        if items and items[0]["status"] != "running":
            status = items[0]
            break
        time.sleep(0.02)
    assert status is not None
    assert status["status"] == "done"
    assert seen["argv"] == ["/usr/bin/ollama", "pull", "qwen2.5:3b"]
    assert "success" in status["output_tail"]


def test_model_switch_api_lists_live_models_and_saves_override(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    import pvse.config as config
    from fastapi.testclient import TestClient
    from pvse.api.main import create_app

    monkeypatch.setenv("PVSE_APP_ENV", "testing")
    monkeypatch.setenv("OMNIROUTER_API_KEY", "omni-env-test-value")
    config.reset_settings()
    monkeypatch.setattr(providers, "_ollama_provider", lambda: None)
    monkeypatch.setattr(providers, "_other_local_providers", lambda: [])
    monkeypatch.setattr(model_setup, "discover_local_environment", lambda: _empty_discovery())
    monkeypatch.setattr(model_setup, "list_installs", lambda: [])
    listing = _Resp(
        {
            "data": [
                {"id": "openai/gpt-6-luna"},
                {"id": "XenApi/deepseek/deepseek-v4.1-flash"},
                {"id": "text-embedding-3-small"},
            ]
        }
    )
    seen = {}

    def fake_get(url, headers=None, timeout=None):
        seen["url"] = url
        seen["headers"] = headers
        return listing

    monkeypatch.setattr(providers, "http_get", fake_get)
    try:
        client = TestClient(create_app())
        response = client.get("/api/v1/providers/omnirouter/models")
        assert response.status_code == 200, response.text
        body = response.json()
        assert seen["url"] == "https://omnirouter.app/api/v1/models"
        assert seen["headers"]["Authorization"] == "Bearer omni-env-test-value"
        assert [row["id"] for row in body["models"]] == [
            "XenApi/deepseek/deepseek-v4.1-flash",
            "openai/gpt-6-luna",
        ]
        assert body["current"] == "openai/gpt-6-luna"
        assert "omni-env-test-value" not in response.text

        switched = client.post(
            "/api/v1/providers/model",
            json={"provider": "omnirouter", "model": "XenApi/deepseek/deepseek-v4.1-flash"},
        )
        assert switched.status_code == 200, switched.text
        assert switched.json()["providers"][0]["model"] == "XenApi/deepseek/deepseek-v4.1-flash"
        assert "omni-env-test-value" not in switched.text
        active = client.get("/api/v1/providers").json()
        assert active["active"] == "omnirouter"
        assert active["providers"][0]["model"] == "XenApi/deepseek/deepseek-v4.1-flash"
        stored = json.loads((tmp_path / "data" / "provider_models.json").read_text())
        assert stored == {"omnirouter": "XenApi/deepseek/deepseek-v4.1-flash"}
        assert client.get("/api/v1/providers/omnirouter/models").json()["current"] == (
            "XenApi/deepseek/deepseek-v4.1-flash"
        )

        reset = client.post("/api/v1/providers/model", json={"provider": "omnirouter", "model": None})
        assert reset.status_code == 200
        assert reset.json()["providers"][0]["model"] == "openai/gpt-6-luna"
        assert not (tmp_path / "data" / "provider_models.json").read_text().count("XenApi")

        bad = client.post("/api/v1/providers/model", json={"provider": "omnirouter", "model": "bad model"})
        assert bad.status_code == 400
        unknown = client.post("/api/v1/providers/model", json={"provider": "nope", "model": "x/y"})
        assert unknown.status_code == 404
        no_key = client.get("/api/v1/providers/openai/models")
        assert no_key.status_code == 400
        assert "Connect a key for OpenAI first" in no_key.json()["detail"]

        external = TestClient(create_app(), client=("203.0.113.7", 1234))
        assert external.post("/api/v1/providers/model", json={"provider": "omnirouter", "model": "x/y"}).status_code == 401
        assert external.get("/api/v1/providers/omnirouter/models").status_code == 401
    finally:
        config.reset_settings()


def test_model_switch_keeps_saved_connection_in_sync(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    import pvse.config as config
    import pvse.api.routes.providers as provider_routes
    from fastapi.testclient import TestClient
    from pvse.api.main import create_app

    monkeypatch.setenv("PVSE_APP_ENV", "testing")
    config.reset_settings()
    monkeypatch.setattr(providers, "_ollama_provider", lambda: None)
    monkeypatch.setattr(providers, "_other_local_providers", lambda: [])
    monkeypatch.setattr(model_setup, "discover_local_environment", lambda: _empty_discovery())
    monkeypatch.setattr(model_setup, "list_installs", lambda: [])
    monkeypatch.setattr(
        provider_routes,
        "verify_connection",
        lambda provider, key, base_url=None, model=None: {
            "provider": provider,
            "label": "OmniRouter",
            "base_url": "https://omnirouter.app/api/v1",
            "model": "openai/gpt-6-luna",
            "api_key": key,
        },
    )
    try:
        client = TestClient(create_app())
        connected = client.post(
            "/api/v1/providers/setup/connect",
            json={"provider": "omnirouter", "api_key": "omni-saved-test-value"},
        )
        assert connected.status_code == 200, connected.text
        switched = client.post(
            "/api/v1/providers/model",
            json={"provider": "omnirouter", "model": "XenApi/deepseek/deepseek-v4.1-flash"},
        )
        assert switched.status_code == 200, switched.text
        saved = json.loads((tmp_path / "connection.json").read_text())
        assert saved["model"] == "XenApi/deepseek/deepseek-v4.1-flash"
        assert client.get("/api/v1/providers").json()["providers"][0]["model"] == (
            "XenApi/deepseek/deepseek-v4.1-flash"
        )
        reset = client.post("/api/v1/providers/model", json={"provider": "omnirouter", "model": ""})
        assert reset.status_code == 200
        saved = json.loads((tmp_path / "connection.json").read_text())
        assert saved["model"] == "openai/gpt-6-luna"
    finally:
        config.reset_settings()


def test_custom_endpoint_model_listing_and_switch(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    import pvse.config as config
    from fastapi.testclient import TestClient
    from pvse.api.main import create_app

    monkeypatch.setenv("PVSE_APP_ENV", "testing")
    config.reset_settings()
    monkeypatch.setenv("PVSE_LLM_BASE_URL", "http://127.0.0.1:8099/v1")
    monkeypatch.setenv("PVSE_LLM_MODEL", "stub-a")
    monkeypatch.setenv("PVSE_LLM_API_KEY", "stub-test-value")
    monkeypatch.setattr(providers, "_ollama_provider", lambda: None)
    monkeypatch.setattr(providers, "_other_local_providers", lambda: [])
    monkeypatch.setattr(model_setup, "discover_local_environment", lambda: _empty_discovery())
    monkeypatch.setattr(model_setup, "list_installs", lambda: [])
    seen = {}

    def fake_get(url, headers=None, timeout=None):
        seen["url"] = url
        seen["headers"] = headers
        return _Resp({"data": [{"id": "stub-a"}, {"id": "stub-b"}]})

    monkeypatch.setattr(providers, "http_get", fake_get)
    try:
        client = TestClient(create_app())
        listed = client.get("/api/v1/providers/custom/models")
        assert listed.status_code == 200, listed.text
        assert seen["url"] == "http://127.0.0.1:8099/v1/models"
        assert listed.json()["current"] == "stub-a"
        assert [row["id"] for row in listed.json()["models"]] == ["stub-a", "stub-b"]
        switched = client.post("/api/v1/providers/model", json={"provider": "custom", "model": "stub-b"})
        assert switched.status_code == 200, switched.text
        active = client.get("/api/v1/providers").json()
        assert active["providers"][0]["model"] == "stub-b"
        reset = client.post("/api/v1/providers/model", json={"provider": "custom", "model": None})
        assert reset.status_code == 200
        assert client.get("/api/v1/providers").json()["providers"][0]["model"] == "stub-a"
    finally:
        config.reset_settings()
