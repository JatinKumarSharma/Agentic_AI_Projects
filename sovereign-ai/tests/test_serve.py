"""Offline tests for the local serving endpoint (DummyBackend, loopback)."""

import json
import threading
import urllib.error
import urllib.request
from dataclasses import replace

import pytest

from sovereign.backends import DummyBackend
from sovereign.config import ConfigError, load_settings
from sovereign.dataset import Example, build_prompt, parse_answer
from sovereign.serve import make_server


@pytest.fixture
def server():
    backend = DummyBackend()
    settings = replace(load_settings(), offline=True)
    srv = make_server(backend, settings, host="127.0.0.1", port=0, max_new_tokens=8)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    try:
        yield srv, backend, settings
    finally:
        srv.shutdown()
        srv.server_close()
        thread.join(timeout=5)


def _request(srv, method, path, payload=None):
    url = f"http://127.0.0.1:{srv.server_address[1]}{path}"
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


def test_health(server):
    srv, backend, _ = server
    status, body = _request(srv, "GET", "/health")
    assert status == 200
    assert body == {"status": "ok", "backend": backend.name}


def test_answer_matches_eval_prompt_and_parser(server):
    srv, backend, settings = server
    question, context = "Is X effective?", "Trial data."
    status, body = _request(srv, "POST", "/answer", {"question": question, "context": context})
    assert status == 200
    example = Example(pubid="serve", question=question, context=context, long_answer="", label="yes")
    expected = backend.answer(build_prompt(example, settings.max_context_chars), 8)
    assert body["answer"] == expected.text.strip()
    assert body["label"] == parse_answer(expected.text)
    assert body["backend"] == backend.name


def test_answer_requires_question(server):
    srv, _, _ = server
    status, body = _request(srv, "POST", "/answer", {"context": "No question here"})
    assert status == 400
    assert "question" in body["error"]


def test_unknown_routes_are_404(server):
    srv, _, _ = server
    status, _ = _request(srv, "GET", "/nope")
    assert status == 404
    status, _ = _request(srv, "POST", "/nope", {"question": "x"})
    assert status == 404


def test_refuses_non_loopback_host():
    settings = replace(load_settings(), offline=True)
    with pytest.raises(ConfigError):
        make_server(DummyBackend(), settings, host="0.0.0.0", port=0)
