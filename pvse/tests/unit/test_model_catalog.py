"""Tests for the curated model catalogue and first-run onboarding state."""

from __future__ import annotations

import json

from pvse.production import model_catalog, model_setup, providers


def _isolate(monkeypatch, tmp_path):
    for preset in providers.PROVIDER_PRESETS.values():
        for name in preset["env_vars"]:
            monkeypatch.delenv(name, raising=False)
    for name in ("PVSE_OLLAMA_URL", "OLLAMA_HOST", "PVSE_OLLAMA_MODEL", "PVSE_LLM_BASE_URL", "PVSE_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("PVSE_PROVIDER_CONNECTION", str(tmp_path / "connection.json"))
    monkeypatch.setenv("PVSE_PROVIDER_SETUP_DIR", str(tmp_path / "setup"))
    monkeypatch.setenv("PVSE_DATA_DIR", str(tmp_path / "data"))


def _empty_discovery(runtimes=None):
    return {
        "runtimes": runtimes or [],
        "binaries": {},
        "model_files": [],
        "runtime_install": model_setup.install_instructions(),
        "ollama_ready": any(r["id"] == "ollama" and (r["running"] or r.get("binary")) for r in (runtimes or [])),
    }


def test_catalog_has_both_categories_with_alternatives_per_task():
    ids = set(model_catalog.MODEL_BY_ID)
    free = [m for m in model_catalog.MODELS if m["category"] == "open_source_free"]
    paid = [m for m in model_catalog.MODELS if m["category"] == "paid"]
    assert len(free) >= 10 and len(paid) >= 10
    for model in free:
        if model["provider"] == "ollama":
            assert model["ollama_tag"] and model["size_gb"]
            assert model["tier"] in ("small", "medium")
        assert model["alternatives"], model["id"]
        assert set(model["alternatives"]) <= ids, model["id"]
        assert model["id"] not in model["alternatives"]
        assert model["source"].startswith("https://")
    assert {m["open_weights"] for m in paid} == {True, False}
    assert any(m["open_weights"] and m["provider"] != "ollama" for m in paid)
    assert any(not m["open_weights"] and m["tier"] == "flagship" for m in paid)

    task_ids = {task["id"] for task in model_catalog.TASKS}
    assert {"script_writing", "video_analysis", "image_analysis", "small_tasks", "general"} == task_ids
    for task in model_catalog.TASKS:
        picks = model_catalog.RECOMMENDATIONS[task["id"]]
        assert set(picks) == {"free", "paid_open_source", "paid_flagship"}
        free_pick = model_catalog.MODEL_BY_ID[picks["free"]]
        assert free_pick["category"] == "open_source_free" and free_pick["ollama_tag"]
        assert task["id"] in free_pick["tasks"]
        paid_open = model_catalog.MODEL_BY_ID[picks["paid_open_source"]]
        assert paid_open["open_weights"] and paid_open["category"] == "paid"
        flagship = model_catalog.MODEL_BY_ID[picks["paid_flagship"]]
        assert not flagship["open_weights"] and flagship["tier"] in ("flagship", "large")


def test_catalog_marks_installed_and_connected_models():
    payload = model_catalog.catalog_payload(["qwen3.5:4b", "gemma4:12b"], ["anthropic", "deepseek"])
    installed = {m["id"] for m in payload["models"] if m["installed"]}
    assert "qwen3.5-4b" in installed and "gemma4-12b" in installed
    # A different size of the same family is not installed.
    assert "qwen3.5-2b" not in installed and "gemma4-e4b" not in installed
    connected = {m["id"] for m in payload["models"] if m["provider_connected"]}
    assert "claude-opus-5-6" in connected and "deepseek-chat" in connected
    assert len(payload["recommendations"]) == 5
    for rec in payload["recommendations"]:
        assert [pick["role"] for pick in rec["picks"]] == ["free", "paid_open_source", "paid_flagship"]
        assert all(pick["alternative_names"] for pick in rec["picks"])


def test_install_questions_offer_missing_task_picks_with_alternatives():
    questions = model_catalog.install_questions(["qwen3.5:4b"], True)
    model_ids = {q["id"].split(":", 1)[1] for q in questions}
    # Qwen3.5 9B is the free pick for both script writing and general; offered once.
    assert "qwen3.5-9b" in model_ids
    qwen = next(q for q in questions if q["id"] == "install_recommended:qwen3.5-9b")
    assert "script writing" in qwen["title"] and "general" in qwen["title"]
    assert len(qwen["options"]) >= 2
    assert all(option["id"] and option["size_gb"] for option in qwen["options"])
    # Already-installed picks are not offered again.
    assert "qwen3.5-4b" not in model_ids
    assert model_catalog.install_questions([], False) == []


def test_onboarding_state_and_setup_state_include_catalog(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    runtimes = [
        {
            "id": "ollama",
            "label": "Ollama",
            "protocol": "ollama",
            "base_url": "http://127.0.0.1:11434",
            "running": True,
            "models": [{"name": "qwen3.5:4b", "size_bytes": 3_400_000_000, "usable": True}],
            "binary": "/usr/bin/ollama",
            "install_url": "https://ollama.com/download",
        }
    ]
    monkeypatch.setattr(model_setup, "discover_local_environment", lambda: _empty_discovery(runtimes))
    monkeypatch.setattr(model_setup, "list_installs", lambda: [])
    monkeypatch.setattr(providers, "_ollama_provider", lambda: None)
    monkeypatch.setattr(providers, "_other_local_providers", lambda: [])
    monkeypatch.setattr(providers, "connection_pool_summary", lambda: [])

    assert model_setup.onboarding_done() is False
    state = model_setup.build_setup_state(authenticated=False, local_owner=True)
    assert state["onboarded"] is False
    assert "catalog" in state
    installed = {m["id"] for m in state["catalog"]["models"] if m["installed"]}
    assert "qwen3.5-4b" in installed
    assert not any(q["id"] == "install_recommended:qwen3.5-4b" for q in state["questions"])
    assert any(q["id"].startswith("install_recommended:") for q in state["questions"])

    marked = model_setup.mark_onboarded()
    assert marked["onboarded"] is True
    assert model_setup.onboarding_done() is True
    assert json.loads((tmp_path / "setup" / "onboarding.json").read_text())["completed_at"]
    assert model_setup.build_setup_state(authenticated=False, local_owner=True)["onboarded"] is True
