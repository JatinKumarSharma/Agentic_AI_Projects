import os

import pytest

# The offline suite mocks model calls; default to the keyless local provider so
# collection does not require a live Groq credential.
os.environ.setdefault("CVI_LLM_PROVIDER", "ollama")

import api


@pytest.fixture(autouse=True)
def reset_abuse_limits(monkeypatch):
    """Keep offline tests deterministic; opt in per rate-limit test."""

    api.rate_limiter.reset()
    monkeypatch.setattr(api.rate_limiter, "enabled", False)
    api.active_voice_streams.clear()

    yield

    api.rate_limiter.reset()
    api.active_voice_streams.clear()
