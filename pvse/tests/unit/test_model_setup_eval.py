"""Golden evaluation set for model setup discovery and questions.

Each case in tests/fixtures/model_setup_eval.json sets the environment, local
runtime HTTP responses, saved connection and model files, then runs the real
setup state builder and checks the detected providers and asked questions.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from pvse.production import model_setup, providers

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "model_setup_eval.json"
CASES = json.loads(FIXTURE.read_text(encoding="utf-8"))["cases"]
LOCAL_MODE_FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "local_mode_eval.json"
LOCAL_MODE_CASES = json.loads(LOCAL_MODE_FIXTURE.read_text(encoding="utf-8"))["cases"]


class _Resp:
    def __init__(self, data):
        self._data = data
        self.status_code = 200

    def raise_for_status(self):
        return None

    def json(self):
        return self._data


def _reset_env(monkeypatch, tmp_path):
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
        "PVSE_API_KEY",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("PVSE_PROVIDER_CONNECTION", str(tmp_path / "connection.json"))
    monkeypatch.setenv("PVSE_PROVIDER_SETUP_DIR", str(tmp_path / "setup"))
    monkeypatch.setenv("PVSE_DATA_DIR", str(tmp_path / "data"))


@pytest.mark.parametrize("case", CASES, ids=[case["name"] for case in CASES])
def test_golden_setup_case(monkeypatch, tmp_path, case):
    _reset_env(monkeypatch, tmp_path)
    for name, value in case.get("env", {}).items():
        monkeypatch.setenv(name, value)
    if case.get("saved_connection"):
        (tmp_path / "connection.json").write_text(json.dumps(case["saved_connection"]), encoding="utf-8")
    for provider_id, model in case.get("model_overrides", {}).items():
        providers.save_model_override(provider_id, model)

    responses = case.get("http", {})

    def fake_get(url, headers=None, timeout=None):
        if url in responses:
            return _Resp(responses[url])
        raise RuntimeError("connection refused")

    monkeypatch.setattr(providers.httpx, "get", fake_get)
    monkeypatch.setattr(providers, "detect_local_binaries", lambda: {})
    monkeypatch.setattr(providers, "scan_model_files", lambda: case.get("model_files", []))
    monkeypatch.setattr(model_setup, "list_installs", lambda: case.get("installs", []))

    started = time.perf_counter()
    state = model_setup.build_setup_state(case.get("authenticated", False), True)
    elapsed = time.perf_counter() - started

    expected = case["expected"]
    assert [provider["id"] for provider in state["providers"]] == expected["provider_ids"]
    assert state["needs_setup"] is expected["needs_setup"]
    for provider_id, model in expected.get("provider_models", {}).items():
        provider = next(row for row in state["providers"] if row["id"] == provider_id)
        assert provider["model"] == model, f"{provider_id} model is {provider['model']}"
    for question_id, model in expected.get("question_models", {}).items():
        question = next(row for row in state["questions"] if row["id"] == question_id)
        assert question["model"] == model, f"{question_id} model is {question['model']}"
    question_ids = {question["id"] for question in state["questions"]}
    assert len(question_ids) == len(state["questions"]), "question ids must be unique"
    for question_id in expected.get("questions_include", []):
        assert question_id in question_ids, f"missing question {question_id}"
    for question_id in expected.get("questions_exclude", []):
        assert question_id not in question_ids, f"unexpected question {question_id}"
    if "model_files" in expected:
        assert [item["name"] for item in state["local"]["model_files"]] == expected["model_files"]
    assert "gsk-eval-dummy" not in json.dumps(state)
    assert "uno-eval-dummy" not in json.dumps(state)
    assert "uno-alias-eval-dummy" not in json.dumps(state)
    assert "sk-omni-eval-dummy" not in json.dumps(state)
    assert "or-eval-dummy" not in json.dumps(state)
    assert elapsed < 5.0


def _empty_discovery():
    return {
        "runtimes": [],
        "binaries": {},
        "model_files": [],
        "runtime_install": model_setup.install_instructions(),
        "ollama_ready": False,
    }


@pytest.mark.parametrize("case", LOCAL_MODE_CASES, ids=[case["name"] for case in LOCAL_MODE_CASES])
def test_golden_local_mode_auth_case(monkeypatch, tmp_path, case):
    from fastapi.testclient import TestClient

    import pvse.config as config
    from pvse.api.main import create_app

    _reset_env(monkeypatch, tmp_path)
    monkeypatch.setenv("PVSE_APP_ENV", "testing")
    for name, value in case.get("env", {}).items():
        monkeypatch.setenv(name, value)
    if case.get("owner_key"):
        monkeypatch.setenv("PVSE_API_KEY", case["owner_key"])
    config.reset_settings()
    monkeypatch.setattr(providers, "_ollama_provider", lambda: None)
    monkeypatch.setattr(providers, "_other_local_providers", lambda: [])
    monkeypatch.setattr(model_setup, "discover_local_environment", _empty_discovery)
    monkeypatch.setattr(model_setup, "list_installs", lambda: [])

    headers = case.get("headers", {})
    secret_values = list(case.get("env", {}).values())
    if case.get("owner_key"):
        secret_values.append(case["owner_key"])
    try:
        client = TestClient(create_app(), client=(case["client_host"], 50000))
        started = time.perf_counter()
        providers_response = client.get("/api/v1/providers", headers=headers)
        setup_response = client.get("/api/v1/providers/setup", headers=headers)
        elapsed = time.perf_counter() - started
        expected = case["expected"]
        assert providers_response.status_code == expected["providers_status"]
        assert setup_response.status_code == expected["setup_status"]
        for secret in secret_values:
            assert secret not in providers_response.text
            assert secret not in setup_response.text
        if expected["providers_status"] == 200:
            body = providers_response.json()
            assert body["authenticated"] is expected["authenticated"]
            assert body["active"] == expected["active"]
            setup = setup_response.json()
            assert setup["local_mode"] is expected["local_mode"]
            assert setup["needs_setup"] is expected["needs_setup"]
            question_ids = {question["id"] for question in setup["questions"]}
            for question_id in expected.get("questions_include", []):
                assert question_id in question_ids, f"missing question {question_id}"
            for question_id in expected.get("questions_exclude", []):
                assert question_id not in question_ids, f"unexpected question {question_id}"
        assert elapsed < 5.0
    finally:
        config.reset_settings()


PICKER_FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "model_picker_eval.json"
PICKER_CASES = json.loads(PICKER_FIXTURE.read_text(encoding="utf-8"))["cases"]


def test_golden_model_picker_eval(monkeypatch, tmp_path):
    """Run every model-picker scenario through the real API and report scores.

    No model is called, so cost is $0; latency is the in-process HTTP round trip.
    """
    from fastapi.testclient import TestClient

    import pvse.config as config
    from pvse.api.main import create_app

    passed = 0
    latencies: list[float] = []
    failures: list[str] = []
    for case in PICKER_CASES:
        case_dir = tmp_path / case["name"]
        case_dir.mkdir(parents=True, exist_ok=True)
        _reset_env(monkeypatch, case_dir)
        monkeypatch.setenv("PVSE_APP_ENV", "testing")
        for name, value in case.get("env", {}).items():
            monkeypatch.setenv(name, value)
        if case.get("saved_connection"):
            (case_dir / "connection.json").write_text(json.dumps(case["saved_connection"]), encoding="utf-8")
        for provider_id, model in case.get("model_overrides", {}).items():
            providers.save_model_override(provider_id, model)
        config.reset_settings()
        monkeypatch.setattr(providers, "_ollama_provider", lambda: None)
        monkeypatch.setattr(providers, "_other_local_providers", lambda: [])
        monkeypatch.setattr(model_setup, "discover_local_environment", _empty_discovery)
        monkeypatch.setattr(model_setup, "list_installs", lambda: [])
        upstream = {"data": [{"id": mid} for mid in case.get("upstream_models", ["stub-a", "stub-b"])]}
        monkeypatch.setattr(providers, "http_get", lambda url, headers=None, timeout=None: _Resp(upstream))
        try:
            started = time.perf_counter()
            client = TestClient(create_app(), client=(case.get("client_host", "testclient"), 50000))
            request = case["request"]
            response = client.request(request["method"], request["path"], json=request.get("json"))
            expected = case["expected"]
            assert response.status_code == expected["status"], f"{response.status_code} {response.text}"
            body = response.json()
            secrets = [
                value
                for name, value in case.get("env", {}).items()
                if name.endswith("_KEY") or name.endswith("_TOKEN")
            ]
            saved_key = (case.get("saved_connection") or {}).get("api_key")
            if saved_key and saved_key != "local":
                secrets.append(saved_key)
            for secret in secrets:
                assert secret not in response.text
            if "models" in expected:
                assert [row["id"] for row in body["models"]] == expected["models"]
            if "current" in expected:
                assert body["current"] == expected["current"]
            if "error_contains" in expected:
                assert expected["error_contains"] in body.get("detail", "")
            if expected.get("then_active_model") is not None:
                active = client.get("/api/v1/providers").json()
                assert active["providers"][0]["model"] == expected["then_active_model"]
                for secret in secrets:
                    assert secret not in json.dumps(active)
            if expected.get("override_file") is not None:
                stored = json.loads((case_dir / "data" / "provider_models.json").read_text())
                assert stored == expected["override_file"]
            if expected.get("connection_model") is not None:
                stored = json.loads((case_dir / "connection.json").read_text())
                assert stored["model"] == expected["connection_model"]
            latencies.append(time.perf_counter() - started)
            passed += 1
        except AssertionError as exc:
            failures.append(f"{case['name']}: {exc}")
        finally:
            config.reset_settings()
    total = len(PICKER_CASES)
    accuracy = 100.0 * passed / total
    mean_ms = 1000.0 * sum(latencies) / max(len(latencies), 1)
    print(
        f"model_picker_eval accuracy={accuracy:.1f}% ({passed}/{total}) "
        f"mean_latency_ms={mean_ms:.1f} total_s={sum(latencies):.2f} cost_usd=0.00"
    )
    assert not failures, "\n".join(failures)
