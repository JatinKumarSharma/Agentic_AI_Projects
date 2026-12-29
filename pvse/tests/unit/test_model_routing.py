"""Tests for the multi-key pool, environment key recognition and per-task routing."""

from __future__ import annotations

import json

import pytest

from pvse.production import model_catalog, model_router, providers
from pvse.production.providers import TextProvider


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
        "PVSE_PROVIDER_POOL",
        "PVSE_MODEL_ROUTES",
        "PVSE_API_KEY",
    ):
        monkeypatch.delenv(name, raising=False)
    for preset in providers.PROVIDER_PRESETS.values():
        model_env = preset.get("model_env")
        if model_env:
            monkeypatch.delenv(model_env, raising=False)
    monkeypatch.setenv("PVSE_PROVIDER_CONNECTION", str(tmp_path / "connection.json"))
    monkeypatch.setenv("PVSE_MODEL_ROUTES", str(tmp_path / "model_routes.json"))
    monkeypatch.setenv("PVSE_PROVIDER_SETUP_DIR", str(tmp_path / "setup"))
    monkeypatch.setenv("PVSE_DATA_DIR", str(tmp_path / "data"))


def _provider(provider_id: str, model: str, kind: str = "cloud", label: str | None = None) -> TextProvider:
    return TextProvider(
        id=provider_id,
        label=label or provider_id.title(),
        kind=kind,  # type: ignore[arg-type]
        base_url="http://127.0.0.1:11434/v1" if kind == "local" else "https://example.test/v1",
        model=model,
        api_key="test-key",
    )


def _connection(provider_id: str, model: str, base_url: str = "https://api.example.test/v1") -> dict:
    return {
        "provider": provider_id,
        "label": provider_id.title(),
        "base_url": base_url,
        "model": model,
        "api_key": f"secret-{provider_id}",
        "local_consent": True,
    }


@pytest.mark.parametrize(
    ("model", "tier"),
    [
        ("gpt-4o-mini", "light"),
        ("qwen2.5:3b", "light"),
        ("llama-3.1-8b-instruct", "light"),
        ("claude-haiku-4-5", "light"),
        ("mistral-medium", "balanced"),
        ("gpt-oss-20b", "balanced"),
        ("gpt-4o", "strong"),
        ("deepseek-r1", "strong"),
        ("llama-3.3-70b-versatile", "strong"),
        ("gpt-oss-120b:free", "strong"),
        ("command-r7b-12-2024", "light"),
    ],
)
def test_model_tier_from_model_id(model, tier):
    assert model_router.model_tier(model) == tier


def test_router_picks_strong_model_for_hard_plan_and_light_local_for_routine_task(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    strong_paid = _provider("openai", "gpt-4o", label="OpenAI")
    balanced_paid = _provider("hyperbolic", "mistral-medium", label="Hyperbolic")
    light_local = _provider("ollama", "qwen2.5:3b", kind="local", label="Ollama")
    pool = [strong_paid, balanced_paid, light_local]

    assert model_router.select_for_task("building_plan", pool).id == "openai"
    assert model_router.select_for_task("vector_plan", pool).id == "openai"
    assert model_router.select_for_task("character_plan", pool).id == "ollama"

    state = model_router.describe(pool)
    by_task = {row["task"]: row for row in state["tasks"]}
    assert by_task["building_plan"]["provider"] == "openai"
    assert by_task["building_plan"]["source"] == "auto"
    assert "reason" in by_task["building_plan"] and by_task["building_plan"]["reason"]
    assert by_task["character_plan"]["provider"] == "ollama"
    assert by_task["character_plan"]["kind"] == "local"
    models = {row["provider"]: row for row in state["models"]}
    assert models["ollama"]["free"] is True and models["ollama"]["local"] is True
    assert models["openai"]["free"] is False
    assert state["any_manual"] is False


def test_free_strong_router_beats_paid_strong_for_planning(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    paid = _provider("openai", "gpt-4o", label="OpenAI")
    free_router = _provider("unorouter", "gpt-oss-120b:free", label="UnoRouter")
    ordered = model_router.rank_providers("building_plan", [paid, free_router], {})
    assert [item.id for item in ordered] == ["unorouter", "openai"]
    profile = model_router.profile_model(free_router)
    assert profile["free"] is True and profile["tier"] == "strong"


def test_manual_route_leads_and_falls_back_when_provider_is_missing(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    strong = _provider("openai", "gpt-4o", label="OpenAI")
    local = _provider("ollama", "qwen2.5:3b", kind="local", label="Ollama")
    pool = [strong, local]

    model_router.save_route("building_plan", "ollama", "qwen2.5:3b")
    ordered = model_router.rank_providers("building_plan", pool)
    assert ordered[0].id == "ollama" and ordered[0].model == "qwen2.5:3b"
    assert ordered[1].id == "openai"
    row = model_router.effective_route("building_plan", pool)
    assert row["source"] == "manual" and row["provider"] == "ollama"
    assert "Chosen by you" in row["reason"]

    model_router.save_route("building_plan", "not-connected")
    row = model_router.effective_route("building_plan", pool)
    assert row["provider"] == "openai"
    assert row["source"] == "auto"
    assert row["note"] and "not connected" in row["note"]

    model_router.save_route("building_plan", None)
    assert model_router.load_routes() == {}
    fresh = model_router.effective_route("building_plan", pool)
    assert fresh["provider"] == "openai" and fresh["source"] == "auto"


def test_taskllm_uses_manual_route_and_tries_next_model_on_failure(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    strong = _provider("openai", "gpt-4o", label="OpenAI")
    local = _provider("ollama", "qwen2.5:3b", kind="local", label="Ollama")
    model_router.save_route("building_plan", "ollama", "qwen2.5:3b")
    calls: list[tuple[str, str]] = []

    def fake_chat(provider, system, user, timeout=90.0):
        calls.append((provider.id, provider.model))
        if provider.id == "ollama":
            raise RuntimeError("local runtime down")
        return '{"ok": true}'

    monkeypatch.setattr(model_router, "chat_json", fake_chat)
    llm = model_router.TaskLLM("building_plan", [strong, local])
    reply = llm("system", "user", 30.0)
    assert reply == '{"ok": true}'
    assert calls == [("ollama", "qwen2.5:3b"), ("openai", "gpt-4o")]
    assert llm.last_provider == "openai" and llm.last_model == "gpt-4o"
    assert llm.attempts[0]["error"] and llm.attempts[1]["error"] is None


def test_routed_llm_routes_each_task_to_its_own_model(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    strong = _provider("openai", "gpt-4o", label="OpenAI")
    local = _provider("ollama", "qwen2.5:3b", kind="local", label="Ollama")
    used: list[str] = []
    monkeypatch.setattr(model_router, "chat_json", lambda provider, system, user, timeout=90.0: used.append(provider.id) or "ok")

    routed = model_router.RoutedLLM([strong, local])
    assert routed("s", "u", 10.0) == "ok"
    planned = routed.for_task("building_plan")
    assert planned.task == "building_plan"
    planned("s", "u", 10.0)
    character = routed.for_task("character_plan")
    character("s", "u", 10.0)
    assert used == ["openai", "openai", "ollama"]
    assert character.last_used == "Ollama · qwen2.5:3b"


def test_connection_pool_keeps_several_keys_and_disconnects_one(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    monkeypatch.setattr(providers, "_ollama_provider", lambda: None)
    monkeypatch.setattr(providers, "_other_local_providers", lambda: [])

    providers.save_connection(_connection("openai", "gpt-4o-mini", "https://api.openai.com/v1"))
    providers.save_connection(_connection("groq", "llama-3.3-70b-versatile", "https://api.groq.com/openai/v1"))
    pool = providers.load_pool()
    assert {item["provider"] for item in pool} == {"openai", "groq"}
    # The most recently connected provider is the primary one and leads the list.
    assert pool[0]["provider"] == "groq"
    summary = providers.connection_pool_summary()
    assert {item["provider"] for item in summary} == {"openai", "groq"}
    assert "secret-" not in json.dumps(summary)

    detected = {item.id for item in providers.detect_text_providers(authenticated=True)}
    assert {"openai", "groq"} <= detected

    assert providers.clear_connection("openai") is True
    remaining = providers.load_pool()
    assert [item["provider"] for item in remaining] == ["groq"]
    detected = {item.id for item in providers.detect_text_providers(authenticated=True)}
    assert "openai" not in detected and "groq" in detected

    assert providers.clear_connection() is True
    assert providers.load_pool() == []
    assert providers.connection_summary() == {"connected": False}


def test_environment_keys_and_new_provider_presets_are_recognized(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    monkeypatch.setattr(providers, "_ollama_provider", lambda: None)
    monkeypatch.setattr(providers, "_other_local_providers", lambda: [])
    monkeypatch.setenv("OPENAI_API_KEY", "sk-openai-test")
    monkeypatch.setenv("DASHSCOPE_API_KEY", "sk-dash-test")
    monkeypatch.setenv("MOONSHOT_API_KEY", "sk-moon-test")
    monkeypatch.setenv("MYSTERY_LLM_API_KEY", "sk-mystery-test")
    monkeypatch.setenv("PVSE_API_KEY", "owner-key")

    found = {item.id: item for item in providers.detect_text_providers(authenticated=True)}
    assert {"openai", "dashscope", "moonshot"} <= set(found)
    assert found["dashscope"].model == "qwen-plus"
    assert found["moonshot"].base_url == "https://api.moonshot.ai/v1"
    assert providers.provider_source("openai") == "env"

    unknown = providers.unrecognized_env_keys()
    assert "MYSTERY_LLM_API_KEY" in unknown
    assert "OPENAI_API_KEY" not in unknown
    assert "DASHSCOPE_API_KEY" not in unknown
    assert "PVSE_API_KEY" not in unknown


def test_provider_routes_for_batch_connect_routing_and_pool_disconnect(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    import pvse.config as config
    import pvse.api.routes.providers as provider_routes
    from fastapi.testclient import TestClient
    from pvse.api.main import create_app

    monkeypatch.setenv("PVSE_APP_ENV", "testing")
    config.reset_settings()
    monkeypatch.setattr(providers, "_ollama_provider", lambda: None)
    monkeypatch.setattr(providers, "_other_local_providers", lambda: [])
    monkeypatch.setattr(providers, "list_provider_models", lambda *args, **kwargs: {"models": []})
    from pvse.production import model_setup

    monkeypatch.setattr(model_setup, "list_installs", lambda: [])

    def fake_verify(provider_id, api_key, base_url=None, model=None):
        if api_key.startswith("bad"):
            raise ValueError("The key was rejected by the provider")
        preset = providers.PROVIDER_PRESETS[provider_id]
        return {
            "provider": provider_id,
            "label": preset["label"],
            "base_url": base_url or preset["base_url"],
            "model": model or preset["model"],
            "api_key": api_key,
        }

    monkeypatch.setattr(provider_routes, "verify_connection", fake_verify)
    try:
        client = TestClient(create_app())
        response = client.post(
            "/api/v1/providers/connect-batch",
            json={
                "keys": [
                    {"provider": "openai", "api_key": "good-openai-secret"},
                    {"provider": "groq", "api_key": "bad-groq-secret"},
                ]
            },
        )
        assert response.status_code == 200, response.text
        body = response.json()
        assert "good-openai-secret" not in response.text and "bad-groq-secret" not in response.text
        results = {item["provider"]: item for item in body["results"]}
        assert results["openai"]["ok"] is True
        assert results["groq"]["ok"] is False and "rejected" in results["groq"]["error"]
        assert [item["provider"] for item in body["state"]["connections"]] == ["openai"]
        assert body["state"]["needs_setup"] is False
        routing = body["state"]["routing"]
        assert {row["task"] for row in routing["tasks"]} >= {
            "vector_plan",
            "building_plan",
            "character_plan",
            "script",
        }
        assert routing["tasks"][1]["provider"] == "openai"

        response = client.post(
            "/api/v1/providers/routing",
            json={"task": "building_plan", "provider": "openai"},
        )
        assert response.status_code == 200, response.text
        state = response.json()
        manual = next(row for row in state["tasks"] if row["task"] == "building_plan")
        assert manual["source"] == "manual" and manual["provider"] == "openai"
        assert manual["auto_provider"] == "openai"
        assert state["any_manual"] is True
        saved = json.loads((tmp_path / "model_routes.json").read_text())
        assert saved["building_plan"]["provider"] == "openai"

        bad = client.post("/api/v1/providers/routing", json={"task": "building_plan", "provider": "nope"})
        assert bad.status_code == 400
        bad_task = client.post("/api/v1/providers/routing", json={"task": "Bad Task!", "provider": "openai"})
        assert bad_task.status_code == 400

        plan = client.post(
            "/api/v1/providers/routing/plan",
            json={"tasks": ["building_plan", "character_plan"]},
        )
        assert plan.status_code == 200
        rows = plan.json()["plan"]
        assert [row["task"] for row in rows] == ["building_plan", "character_plan"]
        assert all(row["provider"] == "openai" for row in rows)

        reset = client.post("/api/v1/providers/routing", json={"task": "building_plan", "provider": "auto"})
        assert reset.status_code == 200 and reset.json()["any_manual"] is False

        removed = client.post("/api/v1/providers/setup/disconnect", json={"provider": "openai"})
        assert removed.status_code == 200
        assert removed.json()["removed"] is True
        assert removed.json()["connections"] == []
    finally:
        config.reset_settings()


@pytest.mark.parametrize(
    ("model_id", "catalog_id"),
    [
        ("ollama/qwen3.5:9b", "qwen3.5-9b"),
        ("qwen3.5:4b-instruct-q4_K_M", "qwen3.5-4b"),
        ("claude-opus-5-6:latest", "claude-opus-5-6"),
        ("gpt-oss-120b:free", "gpt-oss-120b"),
        ("openrouter/free", "openrouter-free"),
        ("gpt-4o", None),
    ],
)
def test_catalog_match_handles_runtime_model_ids(model_id, catalog_id):
    entry = model_catalog.match_model(model_id)
    assert (entry["id"] if entry else None) == catalog_id


def test_router_prefers_catalog_pick_and_explains(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    generic = _provider("ollama", "mistral:7b", kind="local", label="Ollama")
    recommended = _provider("ollama2", "phi4-mini:latest", kind="local", label="Ollama 2")
    pool = [generic, recommended]
    assert model_router.select_for_task("small_tasks", pool).model == "phi4-mini:latest"
    row = model_router.effective_route("small_tasks", pool)
    assert row["catalog_match"] == "pick"
    assert "Top catalogue pick for small tasks" in row["reason"]
    plain = model_router.effective_route("small_tasks", [generic])
    assert plain["catalog_match"] is None


def test_routing_lists_catalog_tasks():
    ids = [spec["id"] for spec in model_router.TASK_CATALOG]
    assert {"video_analysis", "image_analysis", "small_tasks", "general"} <= set(ids)
