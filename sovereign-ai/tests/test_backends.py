"""OllamaBackend tests with a stubbed HTTP layer — no server needed."""

import pytest

from sovereign import backends
from sovereign.backends import OllamaBackend, make_backend
from sovereign.config import ConfigError, Settings


def _settings(tmp_path, **kw):
    base = dict(
        data_dir=tmp_path / "data",
        model_dir=tmp_path / "models",
        output_dir=tmp_path / "out",
        subset_size=20, train_size=16, val_size=4, eval_size=5,
    )
    base.update(kw)
    return Settings(**base)


@pytest.fixture
def stub_http(monkeypatch):
    calls = []

    def fake_post(url, payload, timeout):
        calls.append({"url": url, "payload": payload, "timeout": timeout})
        return {"response": "yes", "eval_count": 1, "done": True}

    monkeypatch.setattr(backends, "_http_post_json", fake_post)
    return calls


class TestOllamaBackend:
    def test_answer_parses_response(self, tmp_path, stub_http):
        s = _settings(tmp_path)
        backend = OllamaBackend(s, model_name="llama3.2:3b")
        gen = backend.answer("Question?\n\nAnswer:", 8)
        assert gen.text == "yes"
        assert gen.completion_tokens == 1
        assert gen.latency_ms >= 0.0
        assert backend.name == "ollama:llama3.2:3b"
        call = stub_http[0]
        assert call["url"] == "http://127.0.0.1:11434/api/generate"
        assert call["payload"]["model"] == "llama3.2:3b"
        assert call["payload"]["stream"] is False
        assert call["payload"]["options"]["temperature"] == 0.0
        assert call["payload"]["options"]["num_predict"] == 8

    def test_defaults_from_settings(self, tmp_path, stub_http):
        s = _settings(tmp_path, ollama_model="gemma3:4b", ollama_url="http://127.0.0.1:9999/")
        backend = OllamaBackend(s)
        assert backend.name == "ollama:gemma3:4b"
        backend.answer("p", 4)
        assert stub_http[0]["url"] == "http://127.0.0.1:9999/api/generate"

    def test_server_down_fails_closed(self, tmp_path, monkeypatch):
        def boom(url, payload, timeout):
            raise ConfigError("request to x failed: connection refused")

        monkeypatch.setattr(backends, "_http_post_json", boom)
        backend = OllamaBackend(_settings(tmp_path))
        with pytest.raises(ConfigError, match="ollama serve"):
            backend.answer("p", 4)

    def test_ollama_error_field_fails_closed(self, tmp_path, monkeypatch):
        def fake(url, payload, timeout):
            return {"error": "model 'nope' not found"}

        monkeypatch.setattr(backends, "_http_post_json", fake)
        backend = OllamaBackend(_settings(tmp_path), model_name="nope")
        with pytest.raises(ConfigError, match="not found"):
            backend.answer("p", 4)

    def test_make_backend_ollama(self, tmp_path):
        s = _settings(tmp_path)
        b = make_backend(s, "ollama", model_name="llama3.2:3b")
        assert isinstance(b, OllamaBackend)
        assert b.name == "ollama:llama3.2:3b"
