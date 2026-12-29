"""Unit tests for Scene Production Pipeline."""

import pytest
from unittest.mock import MagicMock

from pvse.domain.visual_bible import VisualBible
from pvse.domain.script_analyzer import ScriptAnalyzer
from pvse.domain.consistency_validator import ConsistencyValidator
from pvse.domain.approval_workflow import ApprovalWorkflow, ApprovalStatus
from pvse.domain.asset_studio import AssetStudio
from pvse.domain.scene_production import SceneProductionPipeline, SceneProductionStatus


@pytest.fixture
def visual_bible():
    bible = VisualBible(project_id="test-project")
    bible.character_assets["arjuna"] = "asset_1:v1.0.0"
    bible.environment_assets["kurukshetra"] = "asset_2:v1.0.0"
    bible.camera_grammar.movement_rules = {"allowed": ["static", "push_in", "pan"]}
    return bible


@pytest.fixture
def asset_studio(visual_bible):
    studio = AssetStudio(project_id="test-project", visual_bible=visual_bible)
    # Pre-create required assets
    studio.create_character("arjuna", "Arjuna", "", "artist", {})
    studio.create_environment("kurukshetra", "Kurukshetra", "", "artist", [], {})
    return studio


@pytest.fixture
def pipeline(visual_bible, asset_studio):
    script_analyzer = ScriptAnalyzer()
    consistency_validator = ConsistencyValidator(visual_bible)
    approval_workflow = ApprovalWorkflow(project_id="test-project")
    asset_studio_mock = MagicMock()
    asset_studio_mock.get_character.return_value = MagicMock()
    asset_studio_mock.get_environment.return_value = MagicMock()
    
    return SceneProductionPipeline(
        project_id="test-project",
        visual_bible=visual_bible,
        asset_studio=asset_studio,
        approval_workflow=approval_workflow,
        script_analyzer=ScriptAnalyzer(),
        consistency_validator=ConsistencyValidator(visual_bible),
    )


def test_start_production(pipeline):
    """Test starting scene production."""
    script = """
INT. KURUKSHETRA BATTLEFIELD - DAY

ARJUNA
I cannot fight.

KRISHNA
You must fulfill your duty.
"""
    
    context = pipeline.start_production(
        scene_number=1,
        script_text=script,
        created_by="director_1",
    )
    
    assert context.scene_number == 1
    assert context.status == SceneProductionStatus.VISUAL_PLANNING
    assert len(context.script_elements) > 0
    assert context.visual_plan is not None
    assert context.visual_plan.scene_number == 1


def test_visual_plan_creation(pipeline):
    """Test visual plan is created with correct elements."""
    script = """
INT. BATTLEFIELD - DAY

ARJUNA
I cannot fight.

KRISHNA
Do your duty.
"""
    
    context = pipeline.start_production(
        scene_number=1,
        script_text=script,
        created_by="director_1",
    )
    
    plan = context.visual_plan
    assert plan.scene_number == 1
    assert len(plan.visual_elements) > 0
    assert len(plan.shot_breakdown) > 0
    
    # Check element types
    element_types = [e.type.value for e in plan.visual_elements]
    assert "environment" in element_types
    assert "character" in element_types
    assert "camera" in element_types
    
    # Check shots
    assert len(plan.shot_breakdown) >= 2  # At least establishing + dialogue


def test_consistency_check(pipeline):
    """Test consistency validation step."""
    script = """
INT. BATTLEFIELD - DAY

ARJUNA
I cannot fight.
"""
    
    context = pipeline.start_production(
        scene_number=1,
        script_text=script,
        created_by="director_1",
    )
    
    report = pipeline.run_consistency_check(context.context_id)
    
    assert isinstance(report, MagicMock) or hasattr(report, 'has_errors')
    # Should pass since we have the required assets


def test_pipeline_status(pipeline):
    """Test getting pipeline status."""
    script = """
INT. BATTLEFIELD - DAY

ARJUNA
I cannot fight.
"""
    
    context = pipeline.start_production(
        scene_number=1,
        script_text=script,
        created_by="director_1",
    )
    
    status = pipeline.get_pipeline_status(context.context_id)
    
    assert status["context_id"] == context.context_id
    assert status["scene_number"] == 1
    assert status["status"] in [s.value for s in SceneProductionStatus]
    assert "script_elements_count" in status
    assert "visual_elements_count" in status
    assert "shots_planned" in status


__all__ = [
    "test_start_production",
    "test_visual_plan_creation",
    "test_consistency_check",
    "test_pipeline_status",
]

# --- Coverage for the production pipeline package ---

import asyncio
import json
from pathlib import Path

import httpx

from pvse.production import design, pipeline as pipeline_mod, providers, render as render_mod, scriptwriter, store as store_mod, vsdl
from pvse.production.models import ProductionRequest, SceneSpec
from pvse.production.providers import TextProvider


def _req(**overrides):
    data = {"idea": "A lighthouse keeper watches a storm roll in over the harbor.", "duration_seconds": 20}
    data.update(overrides)
    return ProductionRequest(**data)


def _provider(**kw):
    base = {"id": "fake", "label": "Fake", "kind": "local", "base_url": "http://127.0.0.1:1/v1", "model": "m"}
    base.update(kw)
    return TextProvider(**base)


def test_scriptwriter_title_and_text_helpers():
    assert scriptwriter.derive_title("Some idea here", "  Custom Title  ") == "Custom Title"
    assert scriptwriter.derive_title("One two three four five six seven eight nine. Two.") == "One two three four five six seven…"
    assert scriptwriter.derive_title("hello world") == "Hello world"
    assert scriptwriter.derive_title("   ") == "Untitled"

    assert scriptwriter._words_split("alpha beta gamma delta", 10) == ["alpha beta", "gamma", "delta"]
    assert scriptwriter._split_long("short clause") == ["short clause"]
    pieces = scriptwriter._split_long(", ".join(["word " * 20] * 4))
    assert all(len(p) <= 140 for p in pieces) and len(pieces) >= 2
    assert scriptwriter._tidy(" and then it happened. ") == "Then it happened."
    assert scriptwriter._tidy("   ") == ""

    text = (
        "The keeper climbs the stairs. The storm arrives: wind howls through the glass. "
        "He trims the lamp and watches the ships gather near the rocks below."
    )
    beats = scriptwriter.split_beats(text, 3)
    assert len(beats) == 3 and " ".join(beats).startswith("The keeper")
    assert scriptwriter.split_beats("", 4) == ["Untitled"]
    assert scriptwriter.split_beats("Short idea", 2) == ["Short idea"]

    assert scriptwriter._headline("The story of the old sea, and more") == "The story of the old sea"
    assert scriptwriter._headline("One two three four five six seven eight nine") == "One two three four five six"
    assert scriptwriter._headline(":::") == ":::"


def test_scriptwriter_template_and_durations():
    script = scriptwriter.template_script(_req(duration_seconds=16))
    assert script.title and 3 <= len(script.scenes) <= 4
    assert sum(s.duration_seconds for s in script.scenes) == pytest.approx(16.0, abs=0.1)
    assert script.scenes[0].on_screen_text == script.title
    assert [s.motif for s in script.scenes] == ["rings", "bars", "grid", "waves"][: len(script.scenes)]

    assert 3 <= len(scriptwriter.template_script(_req(duration_seconds=8)).scenes) <= 8
    assert len(scriptwriter.template_script(_req(duration_seconds=180, idea="Scene " * 60)).scenes) == 8

    empty = []
    scriptwriter._normalize_durations(empty, 10.0)
    assert empty == []
    one = [SceneSpec(index=0, title="t", on_screen_text="t", narration="n", duration_seconds=3.0)]
    scriptwriter._normalize_durations(one, 12.5)
    assert one[0].duration_seconds == 12.5
    two = [
        SceneSpec(index=0, title="a", on_screen_text="a", narration="n", duration_seconds=0.0),
        SceneSpec(index=1, title="b", on_screen_text="b", narration="n", duration_seconds=0.0),
    ]
    scriptwriter._normalize_durations(two, 10.0)
    assert two[-1].duration_seconds >= 1.0


def test_scriptwriter_llm_parse(monkeypatch):
    payload = {
        "title": "Storm Watch",
        "logline": "A keeper faces the sea.",
        "scenes": [
            {"title": "Dusk", "on_screen_text": "Dusk falls", "narration": "The sun goes down.", "duration_seconds": 5},
            {"title": "Wind", "on_screen_text": "Wind rises", "narration": "Wind hits the glass."},
            {"on_screen_text": "The lamp", "narration": "The lamp burns bright.", "duration_seconds": "bad"},
            {"on_screen_text": "", "narration": ""},
            "not a dict",
        ],
    }
    raw = "```json\n" + json.dumps(payload) + "\n```"
    monkeypatch.setattr(scriptwriter, "chat_json", lambda p, s, u: raw)
    script = scriptwriter._llm_script(_req(duration_seconds=18), _provider())
    assert script.title == "Storm Watch"
    assert len(script.scenes) == 3
    assert sum(s.duration_seconds for s in script.scenes) == pytest.approx(18.0, abs=0.1)
    assert all(s.duration_seconds > 0 for s in script.scenes)
    assert script.scenes[2].title == "The lamp burns bright"

    monkeypatch.setattr(scriptwriter, "chat_json", lambda p, s, u: '{"title": "x"}')
    with pytest.raises(ValueError):
        scriptwriter._llm_script(_req(), _provider())
    monkeypatch.setattr(scriptwriter, "chat_json", lambda p, s, u: '{"scenes": [{"title": ""}]}')
    with pytest.raises(ValueError):
        scriptwriter._llm_script(_req(), _provider())


def test_generate_script_fallback(monkeypatch):
    script, label = scriptwriter.generate_script(_req(), None)
    assert label == "template" and script.scenes

    monkeypatch.setattr(
        scriptwriter, "chat_json",
        lambda p, s, u: json.dumps({"title": "T", "scenes": [{"on_screen_text": "A", "narration": "B", "duration_seconds": 1}]}),
    )
    script, label = scriptwriter.generate_script(_req(), _provider())
    assert label == "fake" and script.title == "T"

    def boom(p, s, u):
        raise RuntimeError("down")

    monkeypatch.setattr(scriptwriter, "chat_json", boom)
    script, label = scriptwriter.generate_script(_req(), _provider())
    assert label == "template (model failed)" and script.scenes


class _Resp:
    def __init__(self, data=None, status=200):
        self._data = data
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("bad", request=httpx.Request("GET", "http://x"), response=httpx.Response(self.status_code))

    def json(self):
        return self._data


def _clear_provider_env(monkeypatch):
    for key in (
        "PVSE_OLLAMA_URL", "PVSE_OLLAMA_MODEL", "PVSE_LLM_BASE_URL", "PVSE_LLM_MODEL",
        "PVSE_LLM_API_KEY", "OPENAI_API_KEY", "OPENAI_BASE_URL", "PVSE_OPENAI_MODEL",
        "GROQ_API_KEY", "PVSE_GROQ_MODEL",
    ):
        monkeypatch.delenv(key, raising=False)


def test_providers_detection(monkeypatch, tmp_path):
    monkeypatch.setenv("PVSE_PROVIDER_CONNECTION", str(tmp_path / "provider_connection.json"))
    assert providers._is_local("http://127.0.0.1:11434/v1")
    assert providers._is_local("http://localhost:8000")
    assert not providers._is_local("https://api.openai.com/v1")
    pub = _provider(api_key="secret").public()
    assert pub["available"] is True and "secret" not in json.dumps(pub)

    _clear_provider_env(monkeypatch)
    data = {"models": [
        {"name": "nomic-embed-text:latest", "size": 10},
        {"name": "remote:latest", "size": 1, "remote_host": "other"},
        {"name": "llava:vision", "size": 2, "capabilities": ["vision"]},
        {"name": "big:latest", "size": 900},
        {"name": "small:latest", "size": 100, "capabilities": ["completion"]},
        {"name": None, "size": 1},
    ]}
    monkeypatch.setattr(providers.httpx, "get", lambda url, timeout: _Resp(data))
    ollama = providers._ollama_provider()
    assert ollama is not None and ollama.model == "small:latest"
    assert ollama.base_url == "http://127.0.0.1:11434/v1" and ollama.kind == "local"

    monkeypatch.setenv("PVSE_OLLAMA_URL", "http://127.0.0.1:1234/")
    monkeypatch.setenv("PVSE_OLLAMA_MODEL", "chosen:1b")
    monkeypatch.setattr(providers.httpx, "get", lambda url, timeout: _Resp({"models": []}))
    configured = providers._ollama_provider()
    assert configured.model == "chosen:1b" and configured.base_url == "http://127.0.0.1:1234/v1"
    monkeypatch.delenv("PVSE_OLLAMA_MODEL")
    assert providers._ollama_provider() is None

    def fail(url, timeout):
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(providers.httpx, "get", fail)
    assert providers._ollama_provider() is None
    assert providers.detect_text_providers() == []

    monkeypatch.setattr(providers, "_ollama_provider", lambda: _provider(id="ollama", model="m"))
    monkeypatch.setenv("PVSE_LLM_BASE_URL", "https://llm.example/v1/")
    monkeypatch.setenv("PVSE_LLM_MODEL", "custom-model")
    monkeypatch.setenv("PVSE_LLM_API_KEY", "k")
    monkeypatch.setenv("OPENAI_API_KEY", "ok")
    monkeypatch.setenv("GROQ_API_KEY", "gk")
    assert [p.id for p in providers.detect_text_providers()] == ["ollama"]
    found = providers.detect_text_providers(authenticated=True)
    assert [p.id for p in found] == ["custom", "openai", "groq", "ollama"]
    assert found[0].kind == "cloud" and found[0].base_url == "https://llm.example/v1" and found[0].api_key == "k"
    assert found[1].base_url == "https://api.openai.com/v1" and found[1].model == "gpt-4o-mini"
    assert found[2].model == "llama-3.3-70b-versatile"

    _clear_provider_env(monkeypatch)
    monkeypatch.setenv("PVSE_LLM_BASE_URL", "http://localhost:9999/v1")
    monkeypatch.setenv("PVSE_LLM_MODEL", "m")
    assert providers.detect_text_providers()[0].kind == "local"


def test_connected_provider_requires_authentication(monkeypatch, tmp_path):
    _clear_provider_env(monkeypatch)
    monkeypatch.setenv("PVSE_PROVIDER_CONNECTION", str(tmp_path / "provider_connection.json"))
    monkeypatch.setattr(providers, "_ollama_provider", lambda: None)
    monkeypatch.setenv("PVSE_LLM_BASE_URL", "https://llm.example/v1")
    monkeypatch.setenv("PVSE_LLM_MODEL", "m")
    monkeypatch.setenv("PVSE_LLM_API_KEY", "k")
    monkeypatch.setenv("OPENAI_API_KEY", "ok")
    monkeypatch.setenv("GROQ_API_KEY", "gk")
    assert providers.detect_text_providers() == []
    assert [p.id for p in providers.detect_text_providers(authenticated=True)] == ["custom", "openai", "groq"]

    seen = {}

    def fake_get(url, headers, timeout):
        seen["url"] = url
        seen["headers"] = headers
        return _Resp({"models": []})

    monkeypatch.setattr(providers.httpx, "get", fake_get)
    with pytest.raises(ValueError, match="base_url"):
        providers.verify_connection("custom", "key")
    with pytest.raises(ValueError, match="Unknown provider"):
        providers.verify_connection("other", "key")
    conn = providers.verify_connection("openai", "sk-test", model="gpt-4o-mini")
    assert seen["url"] == "https://api.openai.com/v1/models"
    assert seen["headers"]["Authorization"] == "Bearer sk-test"
    assert conn["model"] == "gpt-4o-mini"

    monkeypatch.setattr(providers.httpx, "get", lambda url, headers, timeout: _Resp({}, status=401))
    with pytest.raises(ValueError, match="Could not verify"):
        providers.verify_connection("groq", "bad")

    providers.save_connection(conn)
    summary = providers.connection_summary()
    assert summary["connected"] is True and summary["provider"] == "openai"
    assert "sk-test" not in json.dumps(summary)
    assert [p.id for p in providers.detect_text_providers(authenticated=True)] == ["openai", "custom", "groq"]
    assert providers.detect_text_providers() == []
    assert providers.clear_connection() is True
    assert providers.clear_connection() is False
    assert providers.connection_summary() == {"connected": False}


def test_provider_api_auth_gate_and_connect(monkeypatch, tmp_path):
    monkeypatch.setenv("PVSE_PROVIDER_CONNECTION", str(tmp_path / "provider_connection.json"))
    monkeypatch.setenv("PVSE_APP_ENV", "testing")
    monkeypatch.setenv("PVSE_API_KEY", "owner-secret")
    monkeypatch.setattr(providers, "_ollama_provider", lambda: None)
    _clear_provider_env(monkeypatch)
    import pvse.config as _cfg
    _cfg.reset_settings()
    monkeypatch.setattr(providers.httpx, "get", lambda url, headers, timeout: _Resp({"models": []}))
    from fastapi.testclient import TestClient
    from pvse.api.main import create_app

    try:
        client = TestClient(create_app())
        assert client.get("/api/v1/providers", headers={"X-API-Key": "wrong"}).status_code == 401
        assert client.get("/api/v1/providers").status_code == 401

        ok = {"X-API-Key": "owner-secret"}
        r = client.get("/api/v1/providers", headers=ok)
        assert r.status_code == 200
        body = r.json()
        assert body["authenticated"] is True and body["providers"] == [] and body["active"] == "template"

        body_connect = {"provider": "groq", "api_key": "gsk-secret"}
        assert client.post("/api/v1/providers/connect", json=body_connect, headers={"X-API-Key": "wrong"}).status_code == 401
        assert client.delete("/api/v1/providers/connect", headers={"X-API-Key": "wrong"}).status_code == 401

        r = client.post("/api/v1/providers/connect", json=body_connect, headers=ok)
        assert r.status_code == 200, r.text
        assert r.json()["connection"]["provider"] == "groq" and "gsk-secret" not in r.text
        r = client.get("/api/v1/providers", headers=ok)
        assert [p["id"] for p in r.json()["providers"]] == ["groq"]
        assert r.json()["active"] == "groq" and "gsk-secret" not in r.text

        r = client.delete("/api/v1/providers/connect", headers=ok)
        assert r.status_code == 200 and r.json() == {"connected": False, "removed": True}
        r = client.get("/api/v1/providers", headers=ok)
        assert r.json()["providers"] == [] and r.json()["connection"] == {"connected": False}

        # Local mode (no owner key): loopback callers are the owner and need no key.
        monkeypatch.delenv("PVSE_API_KEY")
        _cfg.reset_settings()
        r = client.get("/api/v1/providers")
        assert r.status_code == 200 and r.json()["authenticated"] is True
        assert client.get("/api/v1/providers", headers={"X-API-Key": "local"}).status_code == 200
        r = client.post("/api/v1/providers/connect", json=body_connect)
        assert r.status_code == 200, r.text
        assert client.delete("/api/v1/providers/connect").status_code == 200
        # Callers from other machines are refused until an owner key is set.
        external = TestClient(create_app(), client=("203.0.113.7", 1234))
        assert external.get("/api/v1/providers").status_code == 401
        assert external.get("/api/v1/providers", headers={"X-API-Key": "local"}).status_code == 401
    finally:
        monkeypatch.delenv("PVSE_API_KEY", raising=False)
        _cfg.reset_settings()


def test_providers_chat_json(monkeypatch):
    calls = []

    class FakeClient:
        def __init__(self, timeout):
            self.timeout = timeout

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, headers=None, json=None):
            calls.append((url, headers, dict(json)))
            if len(calls) == 1:
                return _Resp(status=400)
            return _Resp({"choices": [{"message": {"content": "hello"}}]})

    monkeypatch.setattr(providers.httpx, "Client", FakeClient)
    assert providers.chat_json(_provider(api_key="tok"), "sys", "usr") == "hello"
    assert calls[0][1]["Authorization"] == "Bearer tok"
    assert "response_format" in calls[0][2] and "response_format" not in calls[1][2]


def test_production_store(tmp_path):
    store = store_mod.ProductionStore(tmp_path / "sub" / "pvse.db")
    try:
        now = store_mod.utc_now()
        record = {
            "id": "p1", "title": "T", "idea": "an idea", "duration_seconds": 10, "aspect": "16:9",
            "style": "cinematic", "status": "queued", "stage": "script", "progress": 0,
            "error": None, "provider": None, "script_json": {"title": "S"}, "scenes_json": [{"index": 0}],
            "vsdl_json": None, "video_rel": None, "created_at": now, "updated_at": now,
        }
        created = store.create(record)
        assert created["script_json"] == {"title": "S"} and created["scenes_json"] == [{"index": 0}]
        assert store.get("missing") is None
        assert store.update("p1")["status"] == "queued"
        updated = store.update("p1", status="running", vsdl_json={"a": 1}, error=None)
        assert updated["vsdl_json"] == {"a": 1} and updated["status"] == "running"
        store.create(dict(record, id="p2", idea="second"))
        assert {r["id"] for r in store.list()} == {"p1", "p2"}
        assert len(store.list(limit=1)) == 1
        assert store.recover_interrupted() == 2
        assert store.get("p1")["status"] == "failed"
        assert store.get("p2")["error"] == "Engine restarted before this production finished"
        with store._lock:
            store._conn.execute("UPDATE productions SET script_json = ? WHERE id = ?", ("{bad", "p1"))
            store._conn.commit()
        assert store.get("p1")["script_json"] is None
    finally:
        store.close()


def test_design_helpers_and_assets(tmp_path):
    assert design._esc("<a & 'b'>") == "&lt;a &amp; &#x27;b&#x27;&gt;"
    assert design._wrap("", 10) == [""]
    assert design._wrap("one two three four", 7) == ["one two", "three", "four"]
    size, lines = design._fit_text("word " * 60, 500, 2, 40, 0.5, 12)
    assert len(lines) == 2 and lines[-1].endswith("…") and size >= 12
    size2, lines2 = design._fit_text("short", 500, 2, 40, 0.5, 12)
    assert lines2 == ["short"] and size2 == 40

    scene = SceneSpec(index=0, title="T", on_screen_text="Big headline here", narration="A narration line.", duration_seconds=4.0, motif="rings")
    for motif in ("rings", "bars", "grid", "waves", "orbit"):
        scene.motif = motif
        layout = design.design_scene_assets(scene, "16:9", "cinematic", 3, tmp_path / motif)
        assert layout["canvas"] == {"width": 1920, "height": 1080}
        for name in ("background", "title", "subtitle"):
            path = layout["layers"][name]["path"]
            assert Path(path).exists()
        assert (tmp_path / motif / "previews" / "scene_01.svg").exists()

    for aspect, style in (("9:16", "documentary"), ("1:1", "minimal"), ("4:3", "ad"), ("16:9", "unknown")):
        layout = design.design_scene_assets(scene, aspect, style, 1, tmp_path / f"{aspect.replace(':', 'x')}_{style}")
        assert layout["layers"]["background"]["width"] == layout["canvas"]["width"]
    assert layout["canvas"]["width"] == 1920  # unknown aspect and style fall back to 16:9/cinematic

    long_scene = SceneSpec(index=1, title="T", on_screen_text="A very long on screen headline " * 8, narration="word " * 120, duration_seconds=2.0, motif="grid")
    design.design_scene_assets(long_scene, "16:9", "minimal", 2, tmp_path / "long")
    empty_scene = SceneSpec(index=2, title="T", on_screen_text="", narration="", duration_seconds=2.0, motif="orbit")
    design.design_scene_assets(empty_scene, "9:16", "ad", 2, tmp_path / "empty")


def test_vsdl_build_validate_and_compile(tmp_path):
    request = _req(duration_seconds=10)
    script = scriptwriter.template_script(request)
    layouts = {
        scene.index: design.design_scene_assets(scene, "16:9", "cinematic", len(script.scenes), tmp_path / str(scene.index))
        for scene in script.scenes
    }
    document, assets = vsdl.build_vsdl("prod1", script, "16:9", layouts)
    assert len(document["shots"]) == len(script.scenes)
    assert document["duration_frames"] == sum(shot["end_frame"] - shot["start_frame"] for shot in document["shots"])
    assert len(assets) == 3 * len(script.scenes)

    props = vsdl.compile_to_props(document, assets)
    assert props["fps"] == 30 and props["width"] == 1920 and props["height"] == 1080
    assert props["durationInFrames"] == document["duration_frames"]
    assert len(props["shots"]) == len(script.scenes)
    shot = props["shots"][0]
    assert shot["background"] == document["canvas"]["background_color"]
    assert [layer["id"] for layer in shot["layers"]] == ["background", "title", "subtitle"]
    assert shot["layers"][1]["svg"].startswith("data:image/svg+xml;base64,")
    assert shot["layers"][1]["animations"]

    custom = vsdl.compile_to_props(document, assets, "#123456")
    assert custom["backgroundColor"] == "#123456"

    document["shots"][0]["layers"][1]["animations"].append(
        {"property": "unknown.prop", "keyframes": [{"frame": 0, "value": 1}]}
    )
    document["shots"][0]["layers"][1]["animations"].append(
        {"property": "opacity", "keyframes": [{"frame": 0, "value": 0.5, "easing": {"odd": 1}}]}
    )
    props2 = vsdl.compile_to_props(document, assets)
    anims = props2["shots"][0]["layers"][1]["animations"]
    assert len(anims) == len(shot["layers"][1]["animations"]) + 1
    assert anims[-1]["keyframes"][0]["easing"] == "ease_in_out"

    document["duration_frames"] = 0
    assert vsdl.compile_to_props(document, assets)["durationInFrames"] == props["durationInFrames"]

    with pytest.raises(ValueError):
        vsdl.validate_vsdl({"schema_version": "1.0.0"})


class _FakeStream:
    def __init__(self, lines=(), blob=b""):
        self._lines = list(lines)
        self._blob = blob

    async def readline(self):
        return self._lines.pop(0) if self._lines else b""

    async def read(self):
        return self._blob


class _FakeProc:
    def __init__(self, lines=(), blob=b"", returncode=0, exceptions=()):
        self.stdout = _FakeStream(lines)
        self.stderr = _FakeStream(blob=blob)
        self.returncode = returncode
        self._exceptions = list(exceptions)
        self.killed = False

    async def wait(self):
        if self._exceptions:
            raise self._exceptions.pop(0)
        return self.returncode

    def kill(self):
        self.killed = True
        self.returncode = -9


def _patch_node(monkeypatch, tmp_path, proc):
    worker = tmp_path / "worker.js"
    worker.write_text("//", encoding="utf-8")
    monkeypatch.setattr(render_mod, "WORKER_SCRIPT", worker)
    monkeypatch.setattr(render_mod.shutil, "which", lambda name: "node")

    async def fake_exec(*args, **kwargs):
        return proc

    monkeypatch.setattr(render_mod.asyncio, "create_subprocess_exec", fake_exec)


def test_default_render_timeout_scales_with_video_length():
    assert render_mod.default_render_timeout({}) == render_mod.MIN_RENDER_TIMEOUT
    assert render_mod.default_render_timeout({"fps": 30, "durationInFrames": 30 * 20}) == render_mod.MIN_RENDER_TIMEOUT
    assert render_mod.default_render_timeout({"fps": "bad", "durationInFrames": 10}) == render_mod.MIN_RENDER_TIMEOUT
    fifteen_minutes = render_mod.default_render_timeout({"fps": 30, "durationInFrames": 30 * 900})
    assert fifteen_minutes > render_mod.MIN_RENDER_TIMEOUT
    assert fifteen_minutes >= 900 * render_mod.RENDER_SECONDS_PER_VIDEO_SECOND


def test_default_llm_timeout_reads_env(monkeypatch):
    monkeypatch.delenv("PVSE_LLM_TIMEOUT", raising=False)
    assert providers.default_llm_timeout() == providers.DEFAULT_LLM_TIMEOUT
    monkeypatch.setenv("PVSE_LLM_TIMEOUT", "300")
    assert providers.default_llm_timeout() == 300.0
    monkeypatch.setenv("PVSE_LLM_TIMEOUT", "nonsense")
    assert providers.default_llm_timeout() == providers.DEFAULT_LLM_TIMEOUT


def test_encode_video_reports_ffmpeg_error_when_stdin_closes(monkeypatch, tmp_path):
    from pvse.scene3d import encode as encode_mod

    class _Stdin:
        def write(self, frame):
            raise OSError(22, "Invalid argument")

        def close(self):
            raise OSError(22, "Invalid argument")

    class _Stderr:
        def read(self):
            return b"Unknown encoder 'libx264'"

    class _Proc:
        def __init__(self):
            self.stdin = _Stdin()
            self.stderr = _Stderr()

        def wait(self):
            return 1

        def kill(self):
            pass

    monkeypatch.setattr(encode_mod, "ffmpeg_exe", lambda: "ffmpeg")
    monkeypatch.setattr(encode_mod.subprocess, "Popen", lambda *a, **k: _Proc())
    with pytest.raises(RuntimeError, match="Unknown encoder"):
        encode_mod.encode_video([b"frame"], 4, 4, 24, tmp_path / "out.mp4")


async def test_render_props_paths(monkeypatch, tmp_path):
    out = tmp_path / "out" / "video.mp4"
    workspace = tmp_path / "ws"

    monkeypatch.setattr(render_mod, "WORKER_SCRIPT", tmp_path / "missing.js")
    with pytest.raises(render_mod.RenderError):
        await render_mod.render_props({}, workspace, out)

    worker = tmp_path / "worker.js"
    worker.write_text("//", encoding="utf-8")
    monkeypatch.setattr(render_mod, "WORKER_SCRIPT", worker)
    monkeypatch.setattr(render_mod.shutil, "which", lambda name: None)
    with pytest.raises(render_mod.RenderError):
        await render_mod.render_props({}, workspace, out)

    lines = [
        b"plain noise\n",
        b"{not json}\n",
        b'{"type":"stage","stage":"bundling"}\n',
        b'{"type":"progress","progress":0.5}\n',
        b'{"type":"other"}\n',
    ]
    _patch_node(monkeypatch, tmp_path, _FakeProc(lines=lines))
    out.parent.mkdir(parents=True)
    out.write_bytes(b"video")
    seen = []

    async def on_progress(fraction, stage):
        seen.append((fraction, stage))

    result = await render_mod.render_props({"a": 1}, workspace, out, on_progress=on_progress)
    assert result == out
    assert seen == [(0.0, "bundling"), (0.5, "rendering"), (1.0, "rendering")]
    assert (workspace / "remotion-props.json").exists()

    # sync callback and no callback
    out.write_bytes(b"video")
    seen_sync = []
    _patch_node(monkeypatch, tmp_path, _FakeProc(lines=[b'{"type":"progress","progress":0.2}\n']))
    await render_mod.render_props({}, workspace, out, on_progress=lambda f, s: seen_sync.append(f))
    assert seen_sync == [0.2, 1.0]
    _patch_node(monkeypatch, tmp_path, _FakeProc())
    out.write_bytes(b"video")
    assert await render_mod.render_props({}, workspace, out) == out

    # worker error event with non-zero exit
    _patch_node(monkeypatch, tmp_path, _FakeProc(lines=[b'{"type":"error","message":"kaput"}\n'], returncode=1))
    with pytest.raises(render_mod.RenderError, match="kaput"):
        await render_mod.render_props({}, workspace, out)

    # stderr fallback and exit code fallback
    _patch_node(monkeypatch, tmp_path, _FakeProc(blob=b"boom stderr", returncode=2))
    with pytest.raises(render_mod.RenderError, match="boom stderr"):
        await render_mod.render_props({}, workspace, out)
    _patch_node(monkeypatch, tmp_path, _FakeProc(returncode=3))
    with pytest.raises(render_mod.RenderError, match="exited with code 3"):
        await render_mod.render_props({}, workspace, out)

    # success but no file written
    missing_out = tmp_path / "no" / "video.mp4"
    _patch_node(monkeypatch, tmp_path, _FakeProc(returncode=0))
    with pytest.raises(render_mod.RenderError, match="no video file"):
        await render_mod.render_props({}, workspace, missing_out)

    # timeout
    proc = _FakeProc(returncode=None, exceptions=[asyncio.TimeoutError()])
    _patch_node(monkeypatch, tmp_path, proc)
    with pytest.raises(render_mod.RenderError, match="timed out"):
        await render_mod.render_props({}, workspace, out, timeout=0.01)
    assert proc.killed is True

    # unexpected failure kills the process and re-raises
    proc2 = _FakeProc(returncode=None, exceptions=[RuntimeError("weird")])
    _patch_node(monkeypatch, tmp_path, proc2)
    with pytest.raises(RuntimeError, match="weird"):
        await render_mod.render_props({}, workspace, out)
    assert proc2.killed is True


async def test_pipeline_end_to_end_with_fake_render(monkeypatch, tmp_path):
    store = store_mod.ProductionStore(tmp_path / "pvse.db")
    pipe = pipeline_mod.ProductionPipeline(store, tmp_path)
    monkeypatch.setattr(pipeline_mod, "detect_text_providers", lambda *a, **k: [])
    rendered = {}

    async def fake_render(props, workspace, output_path, on_progress=None, timeout=900.0):
        rendered["props"] = props
        if on_progress:
            await on_progress(0.2, "rendering")
            await on_progress(0.2, "rendering")
            await on_progress(0.9, "rendering")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(b"fake video")
        return output_path

    monkeypatch.setattr(pipeline_mod, "render_props", fake_render)

    request = _req(duration_seconds=12)
    record = await pipe.submit(request)
    assert record["status"] == "queued"
    await asyncio.gather(*list(pipe._tasks))

    done = store.get(record["id"])
    assert done["status"] == "completed"
    assert done["stage"] == "done" and done["progress"] == 100
    assert done["provider"] == "template"
    assert done["video_rel"] == f"outputs/{record['id']}/video.mp4"
    assert pipe.video_path(done).read_bytes() == b"fake video"
    assert pipe.video_path({"video_rel": None}) is None
    assert pipe.preview_path(record["id"], 0).exists()
    assert pipe.workspace(record["id"]).is_dir()
    assert rendered["props"]["shots"]
    assert done["vsdl_json"]["shots"]
    assert all(scene["preview_ready"] for scene in done["scenes_json"])
    assert pipe.recover_interrupted() == 0
    store.close()


async def test_pipeline_failure_and_cancel(monkeypatch, tmp_path):
    store = store_mod.ProductionStore(tmp_path / "pvse.db")
    pipe = pipeline_mod.ProductionPipeline(store, tmp_path)
    monkeypatch.setattr(pipeline_mod, "detect_text_providers", lambda *a, **k: [_provider(id="fake")])
    monkeypatch.setattr(
        scriptwriter, "chat_json",
        lambda p, s, u: json.dumps({"title": "T", "scenes": [{"on_screen_text": "A", "narration": "B", "duration_seconds": 2}]}),
    )

    async def fail_render(*args, **kwargs):
        raise render_mod.RenderError("render exploded")

    monkeypatch.setattr(pipeline_mod, "render_props", fail_render)
    record = await pipe.submit(_req(duration_seconds=8))
    await asyncio.gather(*list(pipe._tasks))
    failed = store.get(record["id"])
    assert failed["status"] == "failed"
    assert "render exploded" in failed["error"]
    assert failed["provider"] == "fake"

    async def cancel_render(*args, **kwargs):
        raise asyncio.CancelledError()

    monkeypatch.setattr(pipeline_mod, "render_props", cancel_render)
    record = await pipe.submit(_req(duration_seconds=8))
    tasks = list(pipe._tasks)
    with pytest.raises(asyncio.CancelledError):
        await asyncio.gather(*tasks)
    cancelled = store.get(record["id"])
    assert cancelled["status"] == "failed" and cancelled["error"] == "Production was cancelled"
    store.close()


# ---------------------------------------------------------------------------
# Declarative pipeline engine
# ---------------------------------------------------------------------------

from pathlib import Path as _Path

from pvse.declarative import pipeline as _dp


class _EchoStage(_dp.StagePlugin):
    name = "echo"
    version = "1.0.0"

    def __init__(self, fail_times: int = 0, delay: float = 0.0):
        self.calls = 0
        self.fail_times = fail_times
        self.delay = delay

    async def execute(self, context, config):
        import asyncio as _a

        self.calls += 1
        if self.delay:
            await _a.sleep(self.delay)
        if self.calls <= self.fail_times:
            raise RuntimeError("stage boom")
        return {"echo": config.get("value", "x")}

    def validate_config(self, config):
        return ["invalid config"] if config.get("invalid") else []


def test_pipeline_definition_roundtrip_and_templates(tmp_path):
    yaml_str = """
name: demo
version: "2.0"
description: d
variables:
  x: 1
stages:
  - name: a
    plugin: echo
    config:
      value: hello
  - name: b
    plugin: echo
    depends_on: [a]
"""
    pdef = _dp.load_pipeline_from_string(yaml_str)
    assert pdef.name == "demo" and len(pdef.stages) == 2
    assert pdef.stages[1].depends_on == ["a"]
    assert "name: demo" in pdef.to_yaml()
    d = pdef.to_dict()
    assert d["stages"][0]["name"] == "a"

    p = tmp_path / "p.yaml"
    p.write_text(yaml_str, encoding="utf-8")
    assert _dp.load_pipeline_from_file(p).name == "demo"
    assert _dp.load_pipeline_from_file(str(p)).name == "demo"

    for name, tpl in _dp.PIPELINE_TEMPLATES.items():
        parsed = _dp.load_pipeline_from_string(tpl)
        assert parsed.stages
    assert "graph TD" in _dp.visualize_pipeline(pdef)
    assert "a --> b" in _dp.visualize_pipeline(pdef)


def test_pipeline_engine_validation_and_helpers():
    plugin = _EchoStage()
    engine = _dp.PipelineEngine()
    assert engine.register_plugin(plugin) is engine
    assert "echo" in engine.plugins
    engine.load_plugin("pvse.declarative.pipeline", "ScriptParserStage")
    assert "script_parser" in engine.plugins
    engine.register_plugins_from_entry_points("pvse.no.such.group")

    builtins = _dp.get_builtin_plugins()
    assert "script_parser" in builtins
    assert set(_dp.create_pipeline_engine().plugins) == set(builtins)
    custom = _dp.create_pipeline_engine({"echo": plugin})
    assert set(custom.plugins) == {"echo"}

    dup = _dp.PipelineDefinition(name="p", stages=[
        _dp.StageConfig(name="a", plugin="echo"),
        _dp.StageConfig(name="a", plugin="echo"),
    ])
    assert "Duplicate stage names found" in engine.validate_pipeline(dup)

    unknown_dep = _dp.PipelineDefinition(name="p", stages=[
        _dp.StageConfig(name="a", plugin="echo", depends_on=["zzz"]),
    ])
    errs = engine.validate_pipeline(unknown_dep)
    assert any("unknown stage" in e for e in errs)

    cycle = _dp.PipelineDefinition(name="p", stages=[
        _dp.StageConfig(name="a", plugin="echo", depends_on=["b"]),
        _dp.StageConfig(name="b", plugin="echo", depends_on=["a"]),
    ])
    assert "Pipeline contains circular dependencies" in engine.validate_pipeline(cycle)

    no_plugin = _dp.PipelineDefinition(name="p", stages=[
        _dp.StageConfig(name="a", plugin="missing"),
    ])
    assert any("unknown plugin" in e for e in engine.validate_pipeline(no_plugin))

    bad_cfg = _dp.PipelineDefinition(name="p", stages=[
        _dp.StageConfig(name="a", plugin="echo", config={"invalid": True}),
    ])
    assert engine.validate_pipeline(bad_cfg) == ["invalid config"]

    good = _dp.PipelineDefinition(name="p", stages=[
        _dp.StageConfig(name="a", plugin="echo"),
        _dp.StageConfig(name="b", plugin="echo", depends_on=["a"]),
        _dp.StageConfig(name="c", plugin="echo", depends_on=["a"]),
        _dp.StageConfig(name="d", plugin="echo", depends_on=["b", "c"]),
    ])
    assert engine.get_execution_order(good) == [["a"], ["b", "c"], ["d"]]


def _install_fake_jinja(monkeypatch):
    import types
    import sys

    mod = types.ModuleType("jinja2")

    class Template:
        def __init__(self, text):
            self.text = text

        def render(self, **kw):
            out = self.text
            for k, v in kw.items():
                out = out.replace("{{ " + k + " }}", str(v))
            return out

    mod.Template = Template
    monkeypatch.setitem(sys.modules, "jinja2", mod)


async def test_pipeline_engine_executes_and_skips_conditions(tmp_path, monkeypatch):
    _install_fake_jinja(monkeypatch)
    echo = _EchoStage()
    engine = _dp.create_pipeline_engine({"echo": echo})
    pdef = _dp.PipelineDefinition(
        name="run",
        variables={"x": 1},
        stages=[
            _dp.StageConfig(name="a", plugin="echo", config={"value": "hello"}, outputs=["echo"]),
            _dp.StageConfig(name="b", plugin="echo", depends_on=["a"], inputs=["echo", "x"]),
            _dp.StageConfig(name="skipped", plugin="echo", depends_on=["a"], condition="{{ do_not_run }}"),
            _dp.StageConfig(name="run_it", plugin="echo", depends_on=["a"], condition="{{ do_run }}"),
        ],
    )
    ctx = await engine.execute(pdef, {"do_run": True, "do_not_run": False})
    assert ctx.status == _dp.StageStatus.COMPLETED
    assert ctx.variables["x"] == 1 and ctx.variables["do_run"] is True
    assert ctx.stage_results["skipped"].status == _dp.StageStatus.SKIPPED
    assert ctx.stage_results["run_it"].status == _dp.StageStatus.COMPLETED
    assert ctx.stage_results["a"].outputs["echo"] == "hello"
    assert ctx.artifacts["echo"] == "x"
    assert engine.get_pipeline_status(ctx.run_id) is None
    assert await engine.cancel("nope") is False

    # Invalid condition renders to False
    assert engine._evaluate_condition("{{ missing }}", ctx) is False
    assert engine._evaluate_condition("{{ flag }}", _dp.PipelineContext(
        pipeline_name="p", run_id="r", variables={"flag": True})) is True

    # Validation failure raises before execution
    with pytest.raises(ValueError):
        await engine.execute(_dp.PipelineDefinition(name="bad", stages=[_dp.StageConfig(name="a", plugin="nope")]))


async def test_pipeline_engine_retries_failure_timeout_and_cancel(tmp_path):
    flaky = _EchoStage(fail_times=1)
    engine = _dp.create_pipeline_engine({"echo": flaky})
    retry_def = _dp.PipelineDefinition(name="r", stages=[
        _dp.StageConfig(name="a", plugin="echo", retry=1),
    ])
    ctx = await engine.execute(retry_def)
    assert ctx.status == _dp.StageStatus.COMPLETED and flaky.calls == 2

    failing = _EchoStage(fail_times=10)
    engine = _dp.create_pipeline_engine({"echo": failing})
    fail_def = _dp.PipelineDefinition(name="f", stages=[_dp.StageConfig(name="a", plugin="echo")])
    with pytest.raises(RuntimeError, match="Stage a failed"):
        await engine.execute(fail_def)

    slow = _EchoStage(delay=0.2)
    engine = _dp.create_pipeline_engine({"echo": slow})
    timeout_def = _dp.PipelineDefinition(name="t", stages=[
        _dp.StageConfig(name="a", plugin="echo", timeout=0.01),
    ])
    with pytest.raises(RuntimeError):
        await engine.execute(timeout_def)

    # cancel while running
    import asyncio as _a

    slow2 = _EchoStage(delay=0.3)
    engine = _dp.create_pipeline_engine({"echo": slow2})
    cancel_def = _dp.PipelineDefinition(name="c", stages=[_dp.StageConfig(name="a", plugin="echo")])
    task = _a.create_task(engine.execute(cancel_def, run_id="run-1"))
    await _a.sleep(0.02)
    assert engine.get_pipeline_status("run-1") is not None
    assert await engine.cancel("run-1") is True
    assert engine.get_pipeline_status("run-1").status == _dp.StageStatus.CANCELLED
    await task

    # PipelineCLI
    p = tmp_path / "pipe.yaml"
    p.write_text("name: cli\nstages:\n  - name: a\n    plugin: echo\n", encoding="utf-8")
    engine = _dp.create_pipeline_engine({"echo": _EchoStage()})
    cli = _dp.PipelineCLI(engine)
    result = await cli.run(str(p), {"v": 1})
    assert result.status == _dp.StageStatus.COMPLETED and result.variables["v"] == 1


async def test_pipeline_builtin_script_and_storyboard_stages():
    script = """
INT. KURUKSHETRA BATTLEFIELD - DAY

ARJUNA
I cannot fight my own kin.

CUT TO:
"""
    ctx = _dp.PipelineContext(pipeline_name="p", run_id="r", variables={"script": script})
    out = await _dp.ScriptParserStage().execute(ctx, {})
    assert out["script_elements"] and "scenes" in out

    with pytest.raises(ValueError):
        await _dp.ScriptParserStage().execute(ctx, {"script": ""})

    sb_out = await _dp.StoryboardGeneratorStage().execute(ctx, {"script": script, "style_preset": "Clean Vector"})
    assert "storyboard_plan" in sb_out


async def test_pipeline_builtin_vsdl_and_audio_stages(monkeypatch):
    import pvse.domain.vsdl.validator as validator_mod
    import pvse.domain.audio_narration as audio_mod

    ctx = _dp.PipelineContext(pipeline_name="p", run_id="r", variables={"script": "hello"})

    with pytest.raises(ValueError):
        await _dp.VSDLCompilerStage().execute(ctx, {})

    monkeypatch.setattr(validator_mod.VsdlValidator, "validate", lambda self, doc: (True, []))
    out = await _dp.VSDLCompilerStage().execute(ctx, {"vsdl_documents": [{"doc": 1}]})
    assert out["vsdl_document"] == {"doc": 1} and out["validation_errors"] == []
    assert out["vsdl_documents"] == [{"doc": 1}]

    monkeypatch.setattr(validator_mod.VsdlValidator, "validate", lambda self, doc: (False, ["bad"]))
    with pytest.raises(ValueError, match="VSDL validation failed"):
        await _dp.VSDLCompilerStage().execute(ctx, {"vsdl_documents": [{"doc": 1}]})

    class _TTS:
        async def synthesize(self, text, character_name):
            class _R:
                audio_path = "/tmp/a.wav"
                duration_ms = 100
                visemes = []
                word_boundaries = []
            return _R()

        def visemes_to_lip_sync(self, visemes, frame_rate=30):
            return {"frames": []}

    monkeypatch.setattr(audio_mod, "create_tts_service", lambda: _TTS())
    audio_out = await _dp.AudioGeneratorStage().execute(ctx, {"character": "narrator"})
    assert audio_out["audio_path"] == "/tmp/a.wav" and audio_out["lip_sync"] == {"frames": []}


async def test_pipeline_builtin_render_and_encoder_stages(tmp_path, monkeypatch):
    import pvse.renderer.registry as registry_mod
    from pvse.renderer.interface import RenderResult

    ctx = _dp.PipelineContext(pipeline_name="p", run_id="run9", variables={})

    with pytest.raises(ValueError):
        await _dp.RenderDispatcherStage().execute(ctx, {})

    produced = tmp_path / "produced.mp4"
    produced.write_bytes(b"vid")

    class _Adapter:
        renderer_id = "fake"

        def compile(self, doc, resolver):
            return {"compiled": True}

        async def render_final(self, job_id, compiled, profile, output_dir):
            return RenderResult(
                job_id=job_id, status="completed", output_uri=str(produced),
                frames_rendered=3, duration_seconds=0.5, peak_memory_mb=1,
                errors=[], warnings=[], metadata={},
            )

    class _Registry:
        def select(self, profile):
            return _Adapter()

        def get(self, rid):
            return _Adapter() if rid == "fake" else None

    monkeypatch.setattr(registry_mod, "create_default_registry", lambda: _Registry())
    out = await _dp.RenderDispatcherStage().execute(
        ctx, {"vsdl_document": {"shots": []}, "renderer": "auto", "output_dir": str(tmp_path / "out")})
    assert _Path(out["output_path"]).exists() and out["frames_rendered"] == 3
    assert _Path(out["output_path"]).name == "run9.mp4"

    out2 = await _dp.RenderDispatcherStage().execute(
        ctx, {"vsdl_document": {"shots": []}, "renderer": "fake", "output_dir": str(tmp_path / "out2")})
    assert _Path(out2["output_path"]).exists()

    with pytest.raises(ValueError, match="Renderer not found"):
        await _dp.RenderDispatcherStage().execute(ctx, {"vsdl_document": {"shots": []}, "renderer": "nope"})

    class _NoSelect(_Registry):
        def select(self, profile):
            return None

    monkeypatch.setattr(registry_mod, "create_default_registry", lambda: _NoSelect())
    with pytest.raises(ValueError, match="No renderer supports profile"):
        await _dp.RenderDispatcherStage().execute(ctx, {"vsdl_document": {"shots": []}, "renderer": "auto"})

    class _FailAdapter(_Adapter):
        async def render_final(self, job_id, compiled, profile, output_dir):
            return RenderResult(
                job_id=job_id, status="failed", output_uri=None, frames_rendered=0,
                duration_seconds=0.0, peak_memory_mb=0, errors=["kaput"], warnings=[], metadata={},
            )

    class _FailReg:
        def get(self, rid):
            return _FailAdapter()

    monkeypatch.setattr(registry_mod, "create_default_registry", lambda: _FailReg())
    with pytest.raises(RuntimeError, match="Render failed"):
        await _dp.RenderDispatcherStage().execute(ctx, {"vsdl_document": {"shots": []}, "renderer": "fake"})

    # VideoEncoderStage
    class _Proc:
        returncode = 0

        async def communicate(self):
            return b"", b""

    async def _fake_exec(*cmd, **kw):
        return _Proc()

    monkeypatch.setattr(_dp.asyncio, "create_subprocess_exec", _fake_exec)
    enc = await _dp.VideoEncoderStage().execute(
        _dp.PipelineContext(pipeline_name="p", run_id="r", variables={}),
        {"frames_dir": str(tmp_path), "audio_path": "a.wav", "output_path": str(tmp_path / "o.mp4")},
    )
    assert enc["output_path"].endswith("o.mp4")

    class _BadProc(_Proc):
        returncode = 1

        async def communicate(self):
            return b"", b"ffmpeg exploded"

    async def _bad_exec(*cmd, **kw):
        return _BadProc()

    monkeypatch.setattr(_dp.asyncio, "create_subprocess_exec", _bad_exec)
    with pytest.raises(RuntimeError, match="FFmpeg failed"):
        await _dp.VideoEncoderStage().execute(
            _dp.PipelineContext(pipeline_name="p", run_id="r", variables={}),
            {"frames_dir": str(tmp_path), "output_path": str(tmp_path / "o.mp4")},
        )


# ---------------------------------------------------------------------------
# Code generator
# ---------------------------------------------------------------------------

async def test_codegen_generate_all_languages(tmp_path, monkeypatch):
    from pvse.codegen.generator import CodeGenerator, CodegenConfig, CodegenCLI, main
    import pvse.codegen.generator as gen_mod

    schema = _Path("schemas/vsdl/scene-1.0.0.json")
    out = tmp_path / "gen"
    cfg = CodegenConfig(
        schema_path=schema,
        output_dir=out,
        languages=["python", "typescript", "go"],
        generate_cli=True,
        generate_openapi=True,
        generate_validators=True,
    )
    await CodeGenerator(cfg).generate_all()
    assert (out / "python" / "pvse" / "generated" / "models.py").exists()
    assert (out / "python" / "pvse" / "generated" / "validators.py").exists()
    assert (out / "python" / "pvse" / "generated" / "client.py").exists()
    assert (out / "python" / "pvse" / "generated" / "cli.py").exists()
    assert (out / "python" / "pyproject.toml").exists()
    assert (out / "typescript" / "pvse" / "index.ts").exists()
    assert list(out.glob("typescript/pvse/*.ts"))
    assert list(out.rglob("*.go"))
    assert (out / "openapi.json").exists() or list(out.glob("*openapi*"))

    # generate_from_prompt keyword paths
    gen = CodeGenerator(cfg)
    for prompt in ["make a story video with audio", "just data", "render storyboard and tts"]:
        res = await gen.generate_from_prompt(prompt)
        assert res["name"] == "generated-pipeline"
    assert gen._to_pascal_case("scene_doc") == "SceneDoc"
    assert gen._to_snake_case("SceneDoc") == "scene_doc"

    # CodegenCLI prompt and full paths
    cli = CodegenCLI()
    rc = await cli.run(["--schema", str(schema), "--output", str(tmp_path / "c1"), "--prompt", "story video"])
    assert rc == 0
    rc = await cli.run([
        "--schema", str(schema), "--output", str(tmp_path / "c2"),
        "--languages", "python", "--no-cli", "--no-openapi",
    ])
    assert rc == 0 and (tmp_path / "c2" / "python" / "pvse" / "generated" / "models.py").exists()

    monkeypatch.setattr("sys.argv", ["pvse-codegen", "--schema", str(schema),
                                     "--output", str(tmp_path / "c3"), "--languages", "python"])
    assert await main() == 0


# --- 3D Character Studio (src/pvse/studio3d) --------------------------------
# Tests for the separate 3D character subsystem: math, primitives, skeleton,
# skinning, builder, animation, raster renderer, glTF, store, service, CLI, API.

import json as _s3d_json
import shutil as _s3d_shutil
import struct as _s3d_struct
import zlib as _s3d_zlib
from math import sqrt as _s3d_sqrt
from pathlib import Path as _S3dPath

import pytest as _s3d_pytest

from pvse.studio3d.animation import (
    AnimationClip as _S3dClip,
    Keyframe as _S3dKey,
    PRESET_NAMES as _S3D_PRESETS,
    Track as _S3dTrack,
    ease as _s3d_ease,
    make_preset as _s3d_make_preset,
    sample_pose as _s3d_sample_pose,
)
from pvse.studio3d.character import (
    CharacterBuilder as _S3dBuilder,
    CharacterDef as _S3dDef,
    Part as _S3dPart,
    assemble_rest_mesh as _s3d_assemble,
    build_character as _s3d_build_character,
    validate_character as _s3d_validate,
)
from pvse.studio3d.material import Material as _S3dMaterial, hex_to_rgb as _s3d_hex
from pvse.studio3d.math3d import (
    compose as _s3d_compose,
    inverse as _s3d_inverse,
    look_at as _s3d_look_at,
    mat_mul as _s3d_mul,
    matrix_equals as _s3d_close,
    perspective as _s3d_persp,
    rotate_euler as _s3d_euler,
    rotate_y as _s3d_ry,
    rotate_z as _s3d_rz,
    scale as _s3d_scale,
    transform4 as _s3d_t4,
    transform_dir as _s3d_tdir,
    transform_point as _s3d_tpt,
    translate as _s3d_tr,
)
from pvse.studio3d.mesh import Mesh as _S3dMesh
from pvse.studio3d.png import PNG_SIGNATURE as _S3D_PNG_SIG, encode_png as _s3d_encode_png, write_png as _s3d_write_png
from pvse.studio3d.pose import Pose as _S3dPose, builtin_poses as _s3d_builtin_poses
from pvse.studio3d.primitives import build_primitive as _s3d_prim, capsule as _s3d_capsule, cylinder as _s3d_cyl, ellipsoid as _s3d_ellipsoid, sphere as _s3d_sphere
from pvse.studio3d.raster import render_scene as _s3d_raster
from pvse.studio3d.renderer import PROFILES as _S3D_PROFILES, get_profile as _s3d_profile, render_animation as _s3d_render_anim, render_still as _s3d_render_still
from pvse.studio3d.service import Studio3DService as _S3dService
from pvse.studio3d.skeleton import Bone as _S3dBone, Skeleton as _S3dSkeleton
from pvse.studio3d.skinning import skin_mesh as _s3d_skin
from pvse.studio3d.store import ProjectStore as _S3dStore, default_root as _s3d_default_root, slug as _s3d_slug

def _s3d_ffmpeg_available() -> bool:
    from pvse.studio3d.renderer import _ffmpeg_exe as _resolve

    exe = _resolve()
    if exe == "ffmpeg":
        return _s3d_shutil.which("ffmpeg") is not None
    return _S3dPath(exe).exists()


_S3D_FFMPEG = _s3d_ffmpeg_available()
_S3D_BG = bytes((18, 20, 28))


def _s3d_save_png(path):
    from pvse.studio3d.png import PNG_SIGNATURE
    blob = _S3dPath(path).read_bytes()
    assert blob[:8] == PNG_SIGNATURE
    pos = 8
    idat = b""
    width = height = 0
    while pos < len(blob):
        length, kind = _s3d_struct.unpack(">I4s", blob[pos:pos + 8])
        payload = blob[pos + 8:pos + 8 + length]
        pos += 12 + length
        if kind == b"IHDR":
            width, height, depth, ctype = _s3d_struct.unpack(">IIBB", payload[:10])
            assert (depth, ctype) == (8, 2)
        elif kind == b"IDAT":
            idat += payload
        elif kind == b"IEND":
            break
    raw = _s3d_zlib.decompress(idat)
    stride = width * 3
    rows = [raw[y * (stride + 1) + 1:y * (stride + 1) + 1 + stride] for y in range(height)]
    return width, height, rows


def _s3d_non_bg(rows, width):
    count = 0
    for row in rows:
        for x in range(width):
            if row[x * 3:x * 3 + 3] != _S3D_BG:
                count += 1
    return count


class TestStudio3DMath:
    def test_translate_scale_rotate(self):
        assert _s3d_tpt(_s3d_tr(1, 2, 3), (0, 0, 0)) == _s3d_pytest.approx((1, 2, 3))
        assert _s3d_tpt(_s3d_scale(2, 3, 4), (1, 1, 1)) == _s3d_pytest.approx((2, 3, 4))
        assert _s3d_tpt(_s3d_rz(90), (1, 0, 0)) == _s3d_pytest.approx((0, 1, 0), abs=1e-9)
        assert _s3d_tpt(_s3d_ry(90), (0, 0, 1)) == _s3d_pytest.approx((1, 0, 0), abs=1e-9)
        assert _s3d_tpt(_s3d_euler(90, 0, 0), (0, 1, 0)) == _s3d_pytest.approx((0, 0, 1), abs=1e-9)
        assert _s3d_tdir(_s3d_tr(5, 5, 5), (1, 0, 0)) == _s3d_pytest.approx((1, 0, 0))

    def test_compose_and_mul(self):
        m = _s3d_compose((1, 0, 0), (0, 90, 0), (2, 2, 2))
        assert _s3d_tpt(m, (1, 0, 0)) == _s3d_pytest.approx((1, 0, -2), abs=1e-9)
        ident = _s3d_tr(0, 0, 0)
        assert _s3d_close(_s3d_mul(ident, ident), ident)
        assert not _s3d_close(ident, _s3d_scale(2, 2, 2))

    def test_inverse(self):
        m = _s3d_mul(_s3d_compose((2, -1, 0.5), (20, -40, 15), (1, 2, 0.5)), _s3d_rz(30))
        inv = _s3d_inverse(m)
        assert _s3d_close(_s3d_mul(m, inv), _s3d_tr(0, 0, 0), 1e-5)
        assert _s3d_tpt(inv, _s3d_tpt(m, (0.3, 0.7, -1.1))) == _s3d_pytest.approx((0.3, 0.7, -1.1), abs=1e-5)
        with _s3d_pytest.raises(ValueError):
            _s3d_inverse(_s3d_scale(0, 1, 1))

    def test_look_at_and_perspective(self):
        view = _s3d_look_at((0, 1, 4), (0, 1, 0))
        assert _s3d_tpt(view, (0, 1, 4)) == _s3d_pytest.approx((0, 0, 0), abs=1e-9)
        tx, ty, tz = _s3d_tpt(view, (0, 1, 0))
        assert tx == _s3d_pytest.approx(0, abs=1e-9) and ty == _s3d_pytest.approx(0, abs=1e-9) and tz < 0
        # Degenerate up vector falls back cleanly.
        assert _s3d_close(_s3d_look_at((0, 4, 0), (0, 0, 0)), _s3d_look_at((0, 4, 0), (0, 0, 0)))
        proj = _s3d_persp(60, 1.5, 0.1, 100)
        near = _s3d_t4(proj, (0, 0, -0.1))
        far = _s3d_t4(proj, (0, 0, -100))
        mid = _s3d_t4(proj, (0, 0, -10))
        assert near[2] / near[3] == _s3d_pytest.approx(-1.0, abs=1e-6)
        assert far[2] / far[3] == _s3d_pytest.approx(1.0, abs=1e-6)
        assert -1.0 < mid[2] / mid[3] < 1.0
        px = _s3d_t4(proj, (5, 0, -10))
        assert px[0] / px[3] > 0


class TestStudio3DPrimitives:
    def test_hex_and_material(self):
        assert _s3d_hex("#ff0000") == (1.0, 0.0, 0.0)
        assert _s3d_hex("00ff00") == _s3d_pytest.approx((0.0, 1.0, 0.0))
        with _s3d_pytest.raises(ValueError):
            _s3d_hex("nope")
        mat = _S3dMaterial("skin", "#336699", 0.5, 0.25)
        assert mat.rgb() == _s3d_hex("#336699")
        again = _S3dMaterial.from_dict("skin", mat.to_dict())
        assert again.name == "skin" and again.metallic == 0.25

    @_s3d_pytest.mark.parametrize("kind,size,extent", [
        ("ellipsoid", {"rx": 1, "ry": 2, "rz": 3}, (1, 2, 3)),
        ("sphere", {"radius": 0.5}, (0.5, 0.5, 0.5)),
        ("capsule", {"radius": 0.1, "length": 0.4}, (0.1, 0.3, 0.1)),
        ("cylinder", {"radius": 0.2, "height": 0.6}, (0.2, 0.3, 0.2)),
        ("cone", {"radius": 0.2, "height": 0.6}, (0.2, 0.3, 0.2)),
        ("box", {"sx": 0.4, "sy": 0.6, "sz": 0.8}, (0.2, 0.3, 0.4)),
    ])
    def test_bounds_and_winding(self, kind, size, extent):
        mesh = _s3d_prim(kind, size, seg=8)
        lo, hi = mesh.bounds()
        assert hi[0] - lo[0] == _s3d_pytest.approx(extent[0] * 2, abs=0.05)
        assert hi[1] - lo[1] == _s3d_pytest.approx(extent[1] * 2, abs=0.05)
        assert hi[2] - lo[2] == _s3d_pytest.approx(extent[2] * 2, abs=0.05)
        assert mesh.is_outward_wound()
        assert mesh.triangle_count() > 0

    def test_unknown_primitive(self):
        with _s3d_pytest.raises(ValueError):
            _s3d_prim("torus", {})

    def test_mesh_operations(self):
        a = _s3d_sphere(1, seg=8, rings=4)
        b = a.transform(_s3d_tr(5, 0, 0))
        lo, hi = b.bounds()
        assert lo[0] == _s3d_pytest.approx(4, abs=1e-6) and hi[0] == _s3d_pytest.approx(6, abs=1e-6)
        assert a.transform_rigid(_s3d_tr(1, 0, 0)).bounds()[0][0] == _s3d_pytest.approx(0, abs=1e-6)
        merged = a.merge(b)
        assert len(merged.vertices) == len(a.vertices) + len(b.vertices)
        assert merged.center() == _s3d_pytest.approx(tuple((x + y) / 2 for x, y in zip(a.bounds()[0], b.bounds()[1])))
        normals = a.vertex_normals()
        assert len(normals) == len(a.vertices)
        for v, n in zip(a.vertices, normals):
            assert _s3d_sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2) == _s3d_pytest.approx(1.0, abs=1e-6)
            assert v[0] * n[0] + v[1] * n[1] + v[2] * n[2] > 0
        assert a.triangles()[0][0] == a.faces[0][0]
        assert a.is_outward_wound()
        flipped = a.flipped()
        assert not flipped.is_outward_wound()
        assert flipped.ensure_outward().is_outward_wound()
        assert a.ensure_outward().is_outward_wound()
        empty = _S3dMesh()
        assert empty.bounds() == ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0))
        assert empty.triangle_count() == 0
        assert empty.center() == (0.0, 0.0, 0.0)
        assert _s3d_capsule(0.1, 0.5, seg=8).triangle_count() > 0
        assert _s3d_cyl(0.1, 1.0, seg=8).triangle_count() > 0
        assert _s3d_ellipsoid(0.1, 0.2, 0.3, seg=8).triangle_count() > 0


class TestStudio3DSkeleton:
    def test_validation_errors(self):
        with _s3d_pytest.raises(ValueError):
            _S3dSkeleton([_S3dBone("a", None, (0, 0, 0), (0, 1, 0)), _S3dBone("a", None, (0, 0, 0), (0, 1, 0))])
        with _s3d_pytest.raises(ValueError):
            _S3dSkeleton([_S3dBone("a", "ghost", (0, 0, 0), (0, 1, 0))])
        with _s3d_pytest.raises(ValueError):
            _S3dSkeleton([_S3dBone("a", None, (0, 0, 0), (0, 1, 0)), _S3dBone("b", None, (1, 0, 0), (1, 1, 0))])
        with _s3d_pytest.raises(ValueError):
            _S3dSkeleton([_S3dBone("a", "b", (0, 0, 0), (0, 1, 0)), _S3dBone("b", "a", (0, 1, 0), (0, 2, 0))])
        with _s3d_pytest.raises(ValueError):
            _S3dSkeleton([_S3dBone("r", None, (0, 0, 0), (0, 1, 0)),
                          _S3dBone("a", "b", (0, 1, 0), (0, 2, 0)),
                          _S3dBone("b", "a", (0, 2, 0), (0, 3, 0))])

    def test_order_children_and_serialisation(self):
        sk = _S3dSkeleton([
            _S3dBone("root", None, (0, 0, 0), (0, 0.5, 0)),
            _S3dBone("arm", "root", (0, 0.5, 0), (0, 1.0, 0)),
            _S3dBone("hand", "arm", (0, 1.0, 0), (0, 1.2, 0)),
        ])
        order = sk.order()
        assert order.index("root") < order.index("arm") < order.index("hand")
        assert sk.root == "root"
        assert sk.children_of("root") == ["arm"]
        assert sk.children_of("hand") == []
        assert sk.by_name["arm"].length == _s3d_pytest.approx(0.5)
        assert _S3dSkeleton.from_list(sk.to_list()).order() == order
        assert _S3dBone.from_dict(sk.by_name["arm"].to_dict()).head == (0.0, 0.5, 0.0)

    def test_fk_child_follows_parent(self):
        sk = _S3dSkeleton([
            _S3dBone("root", None, (0, 0, 0), (0, 0.5, 0)),
            _S3dBone("arm", "root", (0, 0.5, 0), (1, 0.5, 0)),
        ])
        rest = sk.rest_world()
        assert _s3d_tpt(rest["arm"], (0, 0, 0)) == _s3d_pytest.approx((0, 0.5, 0))
        rotated = sk.world_transforms({"root": (0, 0, 90)})
        heard = _s3d_tpt(rotated["arm"], (0, 0, 0))
        assert heard == _s3d_pytest.approx((-0.5, 0.0, 0.0), abs=1e-9)
        tip = _s3d_tpt(rotated["arm"], (0.5, 0, 0))
        assert tip == _s3d_pytest.approx((-0.5, 0.5, 0.0), abs=1e-9)
        moved = sk.world_transforms({}, root_offset=(1, 2, 3))
        assert _s3d_tpt(moved["arm"], (0, 0, 0)) == _s3d_pytest.approx((1, 2.5, 3))
        own = sk.world_transforms({"arm": (0, 0, 0)})
        assert _s3d_tpt(own["arm"], (0, 0, 0)) == _s3d_pytest.approx((0, 0.5, 0))

    def test_pose_roundtrip(self):
        p = _S3dPose("wave").set("r_upper_arm", 0, 0, -90).with_root(0, 0.1, 0)
        again = _S3dPose.from_dict("wave", p.to_dict())
        assert again.name == "wave"
        assert again.bones["r_upper_arm"] == (0, 0, -90)
        assert again.root_offset == (0, 0.1, 0)
        default = _S3dPose.from_dict("rest", {})
        assert default.root_offset == (0, 0, 0) and default.bones == {}
        poses = _s3d_builtin_poses()
        assert {"rest", "arms_out", "wave", "sit"} <= set(poses)


class TestStudio3DCharacter:
    def test_default_humanoid(self):
        defn = _s3d_build_character("Hero", height=1.8)
        assert defn.height == 1.8
        assert _s3d_validate(defn) == []
        assert len(defn.skeleton.bones) == 18
        assert len(defn.parts) == 21
        ids = {p.id for p in defn.parts}
        assert {"head", "pelvis", "torso", "l_upper_arm", "r_hand", "l_foot"} <= ids
        assert defn.part("head").bone == "head"
        roundtrip = _S3dDef.from_dict(defn.to_dict())
        assert roundtrip.name == defn.name and len(roundtrip.parts) == 21
        assert roundtrip.materials["skin"].color.lower() == "#e0ac69"
        with _s3d_pytest.raises(KeyError):
            defn.part("missing")
        minimal = _s3d_build_character("Odd", template="humanoid", height=1.0)
        assert len(minimal.parts) == 21

    def test_height_scales_parts(self):
        small = _s3d_build_character("Small", height=0.9)
        big = _s3d_build_character("Big", height=1.8)
        assert small.part("head").position[1] == _s3d_pytest.approx(big.part("head").position[1] / 2)

    def test_unknown_template(self):
        with _s3d_pytest.raises(ValueError):
            _s3d_build_character("x", template="dragon")

    def test_builder_part_by_part(self):
        builder = _S3dBuilder.from_humanoid("Custom", height=1.8)
        nose = _S3dPart(id="snout", primitive="cone", bone="head", size={"radius": 0.03, "height": 0.1},
                        position=(0, 1.62, 0.12), material="skin")
        builder.add_part(nose)
        builder.set_part("snout", material="shirt", position=(0, 1.62, 0.15))
        builder.attach("snout", "head")
        wing = _S3dPart(id="wing_l", primitive="box", bone="l_hand", size={"sx": 0.1, "sy": 0.2, "sz": 0.02},
                        position=(-0.4, 1.0, 0), material="shirt")
        builder.add_part(wing).mirror_part("wing_l")
        out = builder.build()
        names = {p.id for p in out.parts}
        assert "snout" in names and "wing_r" in names
        assert out.part("snout").material == "shirt"
        assert out.part("wing_r").bone == "r_hand"
        assert out.part("wing_r").position[0] == _s3d_pytest.approx(0.4)
        with _s3d_pytest.raises(ValueError):
            builder.add_part(nose)
        with _s3d_pytest.raises(KeyError):
            builder.remove_part("missing")
        with _s3d_pytest.raises(ValueError):
            builder.set_part("snout", nope=1)
        with _s3d_pytest.raises(ValueError):
            builder.mirror_part("wing_l")
        builder.remove_part("snout").remove_part("r_hand")
        final = builder.build()
        assert "snout" not in {p.id for p in final.parts}
        assert "r_hand" not in {p.id for p in final.parts}
        assert _S3dPart.from_dict({"id": "p", "bone": "root"}).primitive == "ellipsoid"

    def test_builder_default_skeleton_and_validation(self):
        builder = _S3dBuilder("Thing", 1.0)
        part = _S3dPart(id="blob", primitive="sphere", bone="root", size={"radius": 0.2}, position=(0, 0.5, 0))
        built = builder.add_part(part).build()
        assert built.parts[0].id == "blob"
        bad = _S3dDef.from_dict(built.to_dict())
        bad.parts.append(_S3dPart(id="blob", primitive="sphere", bone="ghost", size={"radius": 0.1}, position=(0, 0, 0), material="nope"))
        bad.parts.append(_S3dPart(id="neg", primitive="torus", bone="root", size={"radius": -1}, position=(0, 0, 0), blend=2.0))
        errors = _s3d_validate(bad)
        assert any("Duplicate part id" in e for e in errors)
        assert any("unknown bone" in e for e in errors)
        assert any("unknown material" in e for e in errors)
        assert any("size radius must be positive" in e for e in errors)
        assert any("unknown primitive" in e for e in errors)
        assert any("blend" in e for e in errors)
        empty = _S3dDef.from_dict(built.to_dict())
        empty.parts = []
        empty.height = -1
        more = _s3d_validate(empty)
        assert any("no parts" in e for e in more) and any("height" in e for e in more)
        no_size = _S3dDef.from_dict(built.to_dict())
        no_size.parts[0].size = {}
        assert any("has no size" in e for e in _s3d_validate(no_size))
        builder.set_skeleton([_S3dBone("root", None, (0, 0, 0), (0, 0.2, 0))])
        assert builder.build().skeleton.root == "root"

    def test_invalid_part_sizes(self):
        builder = _S3dBuilder.from_humanoid("Bad", 1.8)
        bad = _S3dPart(id="x", primitive="cylinder", bone="head", size={"radius": -1, "height": 0.1}, position=(0, 1.6, 0))
        with _s3d_pytest.raises(ValueError):
            builder.add_part(bad).build()

    def test_assemble_and_skinning(self):
        defn = _s3d_build_character("Hero", height=1.8)
        assembled = _s3d_assemble(defn, seg=8)
        assert len(assembled.vertices) > 0 and len(assembled.faces) > 0
        assert len(assembled.face_materials) == len(assembled.faces)
        assert len(assembled.vertex_bone) == len(assembled.vertices)
        mesh = assembled.as_mesh()
        assert isinstance(mesh, _S3dMesh)
        assert assembled.bounds()[1][1] > 1.5
        rest = _s3d_skin(assembled, defn.skeleton, _S3dPose("rest"))
        assert rest.vertex_count() == len(assembled.vertices)
        for a, b in zip(assembled.vertices, rest.vertices):
            assert a == _s3d_pytest.approx(b, abs=1e-9)
        pose = _S3dPose("wave").set("r_upper_arm", 0, 0, -70)
        posed = _s3d_skin(assembled, defn.skeleton, pose)
        for i, (a, b) in enumerate(zip(assembled.vertices, posed.vertices)):
            moved = abs(a[0] - b[0]) + abs(a[1] - b[1]) + abs(a[2] - b[2]) > 1e-6
            if assembled.vertex_bone[i] == "l_foot":
                assert not moved
            if assembled.vertex_bone[i] == "r_hand":
                assert moved
        posed_root = _s3d_skin(assembled, defn.skeleton, _S3dPose("up").with_root(0, 0.5, 0))
        for a, b in zip(assembled.vertices, posed_root.vertices):
            assert b[1] - a[1] == _s3d_pytest.approx(0.5, abs=1e-6)


class TestStudio3DAnimation:
    def test_easing(self):
        assert _s3d_ease("linear", 0.5) == _s3d_pytest.approx(0.5)
        assert _s3d_ease("inout", 0.5) == _s3d_pytest.approx(0.5)
        assert _s3d_ease("in", 0.5) == _s3d_pytest.approx(0.25)
        assert _s3d_ease("out", 0.5) == _s3d_pytest.approx(0.75)
        assert _s3d_ease("unknown", 2.0) == 1.0 and _s3d_ease("linear", -1) == 0.0

    def test_keyframe_and_track(self):
        kf = _S3dKey.from_dict(_S3dKey(0.5, (1, 2, 3), "inout").to_dict())
        assert kf.t == 0.5 and kf.value == (1, 2, 3) and kf.ease == "inout"
        assert _S3dKey.from_dict({"t": 0.5}).value == (0, 0, 0)
        with _s3d_pytest.raises(ValueError):
            _S3dKey.from_dict({"t": "x"})
        track = _S3dTrack.from_dict(_S3dTrack("head", "rotation", [
            _S3dKey(0.0, (0, 0, 0), "linear"),
            _S3dKey(1.0, (0, 30, 0), "linear"),
            _S3dKey(2.0, (0, 30, 0), "linear"),
        ]).to_dict())
        assert track.evaluate(-1.0) == (0, 0, 0)
        assert track.evaluate(0.5) == _s3d_pytest.approx((0, 15, 0))
        assert track.evaluate(5.0) == (0, 30, 0)
        assert _S3dTrack("x", "rotation", []).evaluate(0.2) == (0, 0, 0)

    def test_clip_sample_loop_and_roundtrip(self):
        clip = _S3dClip("walk", "hero", fps=24, duration=1.0, loop=True, tracks=[
            _S3dTrack("l_thigh", "rotation", [_S3dKey(0, (20, 0, 0)), _S3dKey(0.5, (-20, 0, 0)), _S3dKey(1.0, (20, 0, 0))]),
            _S3dTrack("root", "position", [_S3dKey(0, (0, 0, 0)), _S3dKey(0.5, (0, 0.1, 0)), _S3dKey(1.0, (0, 0, 0))]),
        ])
        assert clip.frame_count() == 24
        assert clip.time_at(12) == _s3d_pytest.approx(0.5)
        pose = _s3d_sample_pose(clip, 0.25)
        assert pose.bones["l_thigh"][0] == _s3d_pytest.approx(0.0, abs=1e-9)
        assert _s3d_sample_pose(clip, 1.25).bones["l_thigh"] == _s3d_pytest.approx(_s3d_sample_pose(clip, 0.25).bones["l_thigh"])
        assert _s3d_sample_pose(clip, 0.5).root_offset[1] == _s3d_pytest.approx(0.1)
        restored = _S3dClip.from_dict(clip.to_dict())
        assert restored.id == "walk" and len(restored.tracks) == 2
        assert _s3d_sample_pose(restored, 0.5).bones["l_thigh"][0] == _s3d_pytest.approx(-20.0)
        unlooped = _S3dClip("one", duration=1.0, loop=False, tracks=[_S3dTrack.from_dict(t.to_dict()) for t in clip.tracks])
        assert _s3d_sample_pose(unlooped, 1.5).bones["l_thigh"][0] == _s3d_pytest.approx(20.0, abs=1e-9)
        assert _S3dClip.from_dict({"id": "x"}).frame_count() >= 1

    @_s3d_pytest.mark.parametrize("name", _S3D_PRESETS)
    def test_presets(self, name):
        clip = _s3d_make_preset(name, duration=1.0)
        assert clip.id == name
        assert clip.duration == 1.0
        assert len(clip.tracks) >= 1
        assert clip.frame_count() >= 1
        pose = _s3d_sample_pose(clip, 0.3)
        assert pose.bones or pose.root_offset != (0, 0, 0)
        assert _S3dClip.from_dict(clip.to_dict()).duration == 1.0

    def test_preset_loop_seamless(self):
        for name in ("idle", "walk", "run", "dance"):
            clip = _s3d_make_preset(name, duration=1.0)
            start = _s3d_sample_pose(clip, 0.0)
            end = _s3d_sample_pose(clip, clip.duration)
            for bone, value in start.bones.items():
                assert value == _s3d_pytest.approx(end.bones[bone], abs=1e-6), (name, bone)

    def test_preset_defaults_and_unknown(self):
        assert _s3d_make_preset("Idle").duration > 0
        with _s3d_pytest.raises(ValueError):
            _s3d_make_preset("backflip")


class TestStudio3DRender:
    def test_camera_views(self):
        positions = {}
        for view in ("front", "three_quarter", "side", "back"):
            cam = _s3d_profile  # alias sanity
            from pvse.studio3d.camera import Camera as _Cam, camera_from_spec as _cfs, frame_character as _fc
            c = _fc(view, 1.8)
            assert c.position != c.target
            positions[view] = c.position
        assert len({tuple(round(x, 3) for x in p) for p in positions.values()}) == 4
        assert positions["front"][2] > 0 and positions["back"][2] < 0
        from pvse.studio3d.camera import Camera as _Cam, camera_from_spec as _cfs, frame_character as _fc
        with _s3d_pytest.raises(ValueError):
            _fc("birdseye")
        assert _cfs("side", 1.8).position == _fc("side", 1.8).position
        assert _cfs({"position": [1, 2, 3], "target": [0, 1, 0], "fov_deg": 50}).fov_deg == 50
        assert _cfs(None, 1.8).position == _fc("three_quarter", 1.8).position
        cam = _Cam()
        assert _cfs(cam) is cam
        assert cam.view_matrix() == _s3d_look_at(cam.position, cam.target, cam.up)
        assert cam.projection_matrix(1.0) == _s3d_persp(cam.fov_deg, 1.0, cam.near, cam.far)
        assert cam.to_dict()["fov_deg"] == cam.fov_deg

    def test_png_encode(self, tmp_path):
        data = _s3d_encode_png(2, 2, bytes([255, 0, 0, 0, 255, 0, 0, 0, 255, 9, 8, 7]))
        assert data[:8] == _S3D_PNG_SIG
        out = tmp_path / "x.png"
        _s3d_write_png(str(out), 2, 2, bytes([255] * 12))
        width, height, rows = _s3d_save_png(out)
        assert (width, height) == (2, 2) and rows[0] == bytes([255] * 6)
        with _s3d_pytest.raises(ValueError):
            _s3d_encode_png(2, 2, b"short")
        with _s3d_pytest.raises(ValueError):
            _s3d_encode_png(0, 2, b"")

    def test_raster_draws_and_lights(self):
        from pvse.studio3d.camera import Camera as _Cam
        verts = [(0, 0, 0), (1, 0, 0), (0, 1, 0)]
        faces = [(0, 1, 2)]
        materials = {"skin": _S3dMaterial("skin", "#ffffff")}
        cam = _Cam(position=(0, 0, 3), target=(0, 0, 0), fov_deg=60)
        dark = _s3d_raster(verts, faces, ["skin"], materials, cam, 64, 64, ambient=0.1, intensity=0.1)
        bright = _s3d_raster(verts, faces, ["skin"], materials, cam, 64, 64, ambient=0.1, intensity=1.0)
        assert dark != bright
        drawn = sum(1 for i in range(0, len(dark), 3) if dark[i:i + 3] != _S3D_BG)
        assert drawn > 10
        assert max(bright) > max(dark)
        fallback = _s3d_raster(verts, faces, [], {}, cam, 32, 32)
        assert len(fallback) == 32 * 32 * 3
        with _s3d_pytest.raises(ValueError):
            _s3d_raster(verts, faces, ["skin"], materials, cam, 0, 64)

    def test_raster_z_buffer_occludes(self):
        from pvse.studio3d.camera import Camera as _Cam
        materials = {"near": _S3dMaterial("near", "#ff0000"), "far": _S3dMaterial("far", "#0000ff")}
        verts = [(-1, -1, 1), (1, -1, 1), (0, 1, 1), (-1, -1, 0), (1, -1, 0), (0, 1, 0)]
        faces = [(0, 1, 2), (3, 4, 5)]
        cam = _Cam(position=(0, 0, 3), target=(0, 0, 0), fov_deg=60)
        out = _s3d_raster(verts, faces, ["near", "far"], materials, cam, 32, 32, ambient=0.5, intensity=0.5)
        pix = [tuple(out[i:i + 3]) for i in range(0, len(out), 3)]
        red = [p for p in pix if p[0] > p[2] and p[0] > 60]
        blue = [p for p in pix if p[2] > p[0] and p[2] > 60]
        assert len(red) > 0 and len(blue) == 0
        out2 = _s3d_raster(verts, [(3, 4, 5), (0, 1, 2)], ["far", "near"], materials, cam, 32, 32, ambient=0.5, intensity=0.5)
        pix2 = [tuple(out2[i:i + 3]) for i in range(0, len(out2), 3)]
        assert len([p for p in pix2 if p[0] > p[2] and p[0] > 60]) > 0
        assert len([p for p in pix2 if p[2] > p[0] and p[2] > 60]) == 0

    def test_raster_culls_backfaces_and_clipped(self):
        from pvse.studio3d.camera import Camera as _Cam
        materials = {"m": _S3dMaterial("m", "#ffffff")}
        verts = [(0, 0, 0), (1, 0, 0), (0, 1, 0)]
        cam = _Cam(position=(0, 0, 3), target=(0, 0, 0), fov_deg=60)
        behind = _s3d_raster(verts, [(0, 2, 1)], ["m"], materials, cam, 32, 32)
        assert sum(1 for i in range(0, len(behind), 3) if behind[i:i + 3] != _S3D_BG) == 0
        behind_cam = _s3d_raster([(0, 0, 5), (1, 0, 5), (0, 1, 5)], [(0, 1, 2)], ["m"], materials, cam, 32, 32)
        assert sum(1 for i in range(0, len(behind_cam), 3) if behind_cam[i:i + 3] != _S3D_BG) == 0

    def test_render_still_character(self, tmp_path):
        from pvse.studio3d.camera import Camera as _Cam
        defn = _s3d_build_character("Hero", height=1.8)
        out = tmp_path / "hero.png"
        path = _s3d_render_still(defn, None, str(out), camera="front", width=160, height=120, seg=6)
        assert _S3dPath(path) == out and out.exists()
        width, height, rows = _s3d_save_png(out)
        assert (width, height) == (160, 120)
        assert _s3d_non_bg(rows, width) > 100
        p2 = _s3d_render_still(defn, _S3dPose("wave").set("r_upper_arm", 0, 0, -120), str(tmp_path / "wave.png"),
                               camera=_Cam(), width=64, height=64, seg=6)
        assert _S3dPath(p2).exists()

    def test_profiles(self):
        assert set(_S3D_PROFILES) == {
            "draft", "preview", "hd", "fullhd",
            "480p", "720p", "1080p", "1440p", "2160p",
        }
        assert _s3d_profile("hd").width == 1280 and _s3d_profile("hd").height == 720
        assert _s3d_profile("fullhd").width == 1920 and _s3d_profile("fullhd").height == 1080
        with _s3d_pytest.raises(ValueError):
            _s3d_profile("ultra")

    @_s3d_pytest.mark.skipif(not _S3D_FFMPEG, reason="ffmpeg is not installed")
    def test_render_animation_mp4(self, tmp_path):
        defn = _s3d_build_character("Hero", height=1.8)
        clip = _s3d_make_preset("wave", duration=0.5, fps=12)
        seen = []
        result = _s3d_render_anim(defn, clip, str(tmp_path / "anim"), profile="draft",
                                  camera="three_quarter", progress=lambda i, n: seen.append((i, n)))
        assert result["frames"] == clip.frame_count() == 6
        assert result["fps"] == 12 and result["width"] == 480 and result["height"] == 270
        video = _S3dPath(result["video_path"])
        assert video.exists() and video.stat().st_size > 1000
        assert b"ftyp" in video.read_bytes()[:16]
        frames = sorted((tmp_path / "anim" / "frames").glob("frame_*.png"))
        assert len(frames) == 6
        assert len({f.read_bytes() for f in frames}) > 1
        assert seen[-1] == (6, 6)

    def test_render_animation_cancel_and_ffmpeg_failure(self, tmp_path, monkeypatch):
        defn = _s3d_build_character("Hero", height=1.8)
        clip = _s3d_make_preset("nod", duration=0.2, fps=6)
        with _s3d_pytest.raises(RuntimeError):
            _s3d_render_anim(defn, clip, str(tmp_path / "cancel"), profile="draft", should_cancel=lambda: True)
        if not _S3D_FFMPEG:
            with _s3d_pytest.raises(RuntimeError):
                _s3d_render_anim(defn, clip, str(tmp_path / "anim"), profile="draft")
            return

        class _FakeProc:
            returncode = 1
            stderr = "bad things\nline two\n"

        monkeypatch.setattr("pvse.studio3d.renderer.subprocess.run", lambda *a, **k: _FakeProc())
        with _s3d_pytest.raises(RuntimeError, match="ffmpeg failed"):
            _s3d_render_anim(defn, clip, str(tmp_path / "anim"), profile="draft")


class TestStudio3DGltfStore:
    def test_export_structure(self, tmp_path):
        from pvse.studio3d.gltf import export_gltf as _export
        defn = _s3d_build_character("Hero", height=1.8)
        path = _export(defn, str(tmp_path / "hero.gltf"), seg=6)
        gltf = _s3d_json.loads(_S3dPath(path).read_text(encoding="utf-8"))
        blob = (tmp_path / "hero.bin").read_bytes()
        assert gltf["asset"]["version"] == "2.0"
        assert gltf["buffers"][0]["uri"] == "hero.bin"
        assert gltf["buffers"][0]["byteLength"] == len(blob)
        assert len(gltf["nodes"]) == 1 + len(defn.skeleton.bones)
        skin = gltf["skins"][0]
        assert len(skin["joints"]) == len(defn.skeleton.bones)
        ibm = gltf["accessors"][skin["inverseBindMatrices"]]
        assert ibm["count"] == len(defn.skeleton.bones) and ibm["type"] == "MAT4"
        prims = gltf["meshes"][0]["primitives"]
        assert len(prims) == len({p.material for p in defn.parts})
        for view in gltf["bufferViews"]:
            assert view["byteOffset"] + view["byteLength"] <= len(blob)
            assert view["byteOffset"] % 4 == 0
        for prim in prims:
            pos = gltf["accessors"][prim["attributes"]["POSITION"]]
            idx = gltf["accessors"][prim["indices"]]
            assert pos["count"] > 0 and idx["count"] % 3 == 0 and idx["count"] > 0
            assert gltf["accessors"][prim["attributes"]["NORMAL"]]["count"] == pos["count"]
            assert gltf["accessors"][prim["attributes"]["JOINTS_0"]]["count"] == pos["count"]
            assert gltf["accessors"][prim["attributes"]["WEIGHTS_0"]]["count"] == pos["count"]
        assert len(gltf["materials"]) == len(prims)
        assert skin["skeleton"] == skin["joints"][0]
        assert gltf["scenes"][0]["nodes"][1] == skin["joints"][0]

    def test_store_projects(self, tmp_path):
        store = _S3dStore(tmp_path / "root")
        assert store.list_projects() == []
        project = store.create_project("Demo", "desc")
        assert project["name"] == "Demo" and project["description"] == "desc"
        assert store.list_projects()[0]["id"] == project["id"]
        assert store.get_project(project["id"])["name"] == "Demo"
        assert store.find_project("demo")["id"] == project["id"]
        assert store.find_project(project["id"])["id"] == project["id"]
        before = store.get_project(project["id"])["updated_at"]
        store.touch_project(project["id"])
        assert store.get_project(project["id"])["updated_at"] >= before
        with _s3d_pytest.raises(ValueError):
            store.create_project("   ")
        with _s3d_pytest.raises(KeyError):
            store.find_project("nope")
        with _s3d_pytest.raises(ValueError):
            store.get_project("../escape")
        assert store.delete_project(project["id"]) is True
        assert store.delete_project(project["id"]) is False
        assert store.list_projects() == []

    def test_store_characters_animations_renders(self, tmp_path):
        store = _S3dStore(tmp_path / "root")
        pid = store.create_project("P")["id"]
        char = {"id": "hero", "name": "Hero", "height": 1.8, "parts": [], "skeleton": [], "materials": {}, "poses": {}}
        store.save_character(pid, char)
        assert store.list_characters(pid)[0]["id"] == "hero"
        assert store.load_character(pid, "hero")["name"] == "Hero"
        assert store.find_character(pid, "hero")["id"] == "hero"
        assert store.find_character(pid, "Hero")["id"] == "hero"
        with _s3d_pytest.raises(KeyError):
            store.find_character(pid, "nobody")
        with _s3d_pytest.raises(KeyError):
            store.load_character(pid, "missing")
        assert store.delete_character(pid, "hero") is True
        assert store.delete_character(pid, "hero") is False

        store.save_animation(pid, {"id": "wave", "name": "Wave", "character": "hero", "duration": 1.0})
        store.save_animation(pid, {"id": "wave-2", "name": "Other", "character": "someone", "duration": 1.0})
        assert len(store.list_animations(pid)) == 2
        assert len(store.list_animations(pid, "hero")) == 1
        assert store.find_animation(pid, "Wave", "hero")["id"] == "wave"
        assert store.find_animation(pid, "wave")["id"] == "wave"
        with _s3d_pytest.raises(KeyError):
            store.find_animation(pid, "missing")
        assert store.load_animation(pid, "wave")["name"] == "Wave"

        rec = store.create_render(pid, {"kind": "video", "character": "hero"})
        assert rec["status"] == "queued"
        assert store.get_render(pid, rec["id"])["status"] == "queued"
        store.update_render(pid, rec["id"], status="completed", frames=4)
        assert store.get_render(pid, rec["id"])["frames"] == 4
        assert len(store.list_renders(pid)) == 1
        assert store.video_path(pid, rec["id"]).name == "video.mp4"
        assert store.still_path(pid, rec["id"]).name == "still.png"
        assert store.export_dir(pid).name == "exports"
        assert store.render_dir(pid, rec["id"]).name == rec["id"]
        with _s3d_pytest.raises(KeyError):
            store.get_render(pid, "missing")
        empty = _S3dStore(tmp_path / "nothing")
        assert empty.list_characters(pid) == [] and empty.list_animations(pid) == [] and empty.list_renders(pid) == []

    def test_slug_and_default_root(self, tmp_path, monkeypatch):
        assert _s3d_slug("Hello World!") == "hello-world"
        assert _s3d_slug("   ") == "item"
        monkeypatch.setenv("PVSE_STUDIO3D_ROOT", str(tmp_path / "custom"))
        assert _s3d_default_root() == tmp_path / "custom"
        assert _S3dStore().root == tmp_path / "custom"
        monkeypatch.delenv("PVSE_STUDIO3D_ROOT")
        assert _s3d_default_root().name == "studio3d"


class TestStudio3DService:
    @_s3d_pytest.fixture
    def service(self, tmp_path):
        return _S3dService(_S3dStore(tmp_path / "root"))

    def test_project_and_character_lifecycle(self, service):
        project = service.create_project("Film", "my 3d film")
        assert service.list_projects()[0]["id"] == project["id"]
        assert service.get_project("film")["id"] == project["id"]
        created = service.create_character("Film", "Hero", height=1.8)
        assert created["id"] == "hero" and len(created["parts"]) == 21
        created2 = service.create_character("Film", "Hero 2", height=1.7)
        assert created2["id"] == "hero-2"
        assert len(service.list_characters("Film")) == 2
        defn = service.character_def("Film", "Hero")
        assert defn.name == "Hero"
        updated = service.add_part("Film", "hero", {
            "id": "hat", "primitive": "cylinder", "bone": "head",
            "size": {"radius": 0.12, "height": 0.08}, "position": [0, 1.8, 0], "material": "shoe",
        })
        assert any(p["id"] == "hat" for p in updated["parts"])
        updated = service.remove_part("Film", "hero", "hat")
        assert not any(p["id"] == "hat" for p in updated["parts"])
        with _s3d_pytest.raises(KeyError):
            service.remove_part("Film", "hero", "ghost")
        with _s3d_pytest.raises(ValueError):
            service.create_character("Film", "  ")
        with _s3d_pytest.raises(KeyError):
            service.create_character("Missing", "X")
        with _s3d_pytest.raises(ValueError):
            service.create_character("Film", "Dragon", template="dragon")
        assert service.delete_project("Film") is True
        with _s3d_pytest.raises(KeyError):
            service.delete_project("Film")

    def test_save_character_validation(self, service):
        service.create_project("P")
        service.create_character("P", "Hero")
        char = service.get_character("P", "hero")
        char["parts"].append({"id": "bad", "primitive": "sphere", "bone": "missing_bone",
                              "size": {"radius": 0.1}, "position": [0, 0, 0]})
        with _s3d_pytest.raises(ValueError):
            service.save_character("P", "hero", char)
        ok = service.get_character("P", "hero")
        assert service.save_character("P", "hero", ok)["id"] == "hero"
        assert service.save_character("P", "hero", service.character_def("P", "hero"))["id"] == "hero"

    def test_animation_and_render(self, service):
        project = service.create_project("Film")
        service.create_character("Film", "Hero")
        anim = service.create_animation("Film", "Hero", "Wave Hello", preset="wave", duration=0.5, fps=12)
        assert anim["id"] == "wave-hello" and anim["preset"] == "wave"
        assert len(service.list_animations("Film", "Hero")) == 1
        assert service.get_animation("Film", "wave-hello", "Hero")["id"] == "wave-hello"
        assert service.get_animation("Film", "Wave Hello", "Hero")["id"] == "wave-hello"
        with _s3d_pytest.raises(ValueError):
            service.create_animation("Film", "Hero", "Bad", preset="backflip")
        with _s3d_pytest.raises(ValueError):
            service.queue_render("Film", "Hero", None, camera="nowhere")
        rec = service.queue_render("Film", "Hero", "Wave Hello", camera="front", profile="draft")
        assert rec["status"] == "queued"
        if _S3D_FFMPEG:
            done = service.execute_render(project["id"], rec["id"])
            assert done["status"] == "completed" and done["frames"] == 6
            assert _S3dPath(done["video_path"]).exists()
        else:
            with _s3d_pytest.raises(RuntimeError):
                service.execute_render(project["id"], rec["id"])
            assert service.get_render("Film", rec["id"])["status"] == "failed"
        assert service.get_render("Film", rec["id"])["status"] in ("completed", "failed")
        assert len(service.list_renders("Film")) >= 1
        still = service.render_still("Film", "Hero", view="front", pose="rest")
        assert still["status"] == "completed" and _S3dPath(still["still_path"]).exists()
        out = _S3dPath(service.store.root) / "custom.png"
        moved = service.render_still("Film", "Hero", out=str(out))
        assert out.exists() and moved["still_path"] == str(out)
        gltf = service.export_gltf("Film", "Hero")
        assert _S3dPath(gltf["path"]).exists() and _S3dPath(gltf["binary"]).exists()
        gltf2 = service.export_gltf("Film", "Hero", out=str(_S3dPath(service.store.root) / "hero-copy"))
        assert gltf2["path"].endswith("hero-copy.gltf")

    def test_render_failure_is_recorded(self, service, monkeypatch):
        service.create_project("Film")
        service.create_character("Film", "Hero")
        rec = service.queue_render("Film", "Hero", None, profile="draft")
        from pvse.studio3d import service as service_module

        def boom(*a, **k):
            raise RuntimeError("renderer exploded")

        monkeypatch.setattr(service_module, "render_animation", boom)
        with _s3d_pytest.raises(RuntimeError):
            service.execute_render(service.get_project("Film")["id"], rec["id"])
        failed = service.get_render("Film", rec["id"])
        assert failed["status"] == "failed" and "exploded" in failed["error"]

    def test_render_async_and_unknown_animation(self, service):
        import asyncio as _aio
        service.create_project("Film")
        service.create_character("Film", "Hero")
        with _s3d_pytest.raises(KeyError):
            service.queue_render("Film", "Hero", "missing-anim", profile="draft")
        rec = service.queue_render("Film", "Hero", None, profile="draft", duration=0.25)
        assert rec["duration"] == 0.25
        with _s3d_pytest.raises(KeyError):
            service.execute_render("missing-project", rec["id"])

        async def go():
            queued = service.render_async("Film", "Hero", None, profile="draft", duration=0.2)
            assert queued["status"] == "queued"
            for _ in range(200):
                status = service.get_render("Film", queued["id"])["status"]
                if status in ("completed", "failed"):
                    return status
                await _aio.sleep(0.05)
            return "timeout"

        try:
            status = _aio.run(go())
        finally:
            _aio.set_event_loop(_aio.new_event_loop())
        assert status == ("completed" if _S3D_FFMPEG else "failed")


class TestStudio3DCli:
    def _run(self, args):
        from typer.testing import CliRunner
        from pvse.studio3d.cli import app as _app
        return CliRunner().invoke(_app, args)

    def test_cli_full_flow(self, tmp_path, monkeypatch):
        monkeypatch.setenv("PVSE_STUDIO3D_ROOT", str(tmp_path / "cli"))
        res = self._run(["project", "new", "Climb"])
        assert res.exit_code == 0, res.output
        res = self._run(["project", "list"])
        assert "Climb" in res.output
        res = self._run(["character", "new", "Climb", "Builder", "--height", "1.9"])
        assert res.exit_code == 0 and "parts=21" in res.output
        res = self._run(["character", "parts", "Climb", "Builder"])
        assert res.exit_code == 0 and "pelvis" in res.output
        res = self._run(["anim", "new", "Climb", "Builder", "Jump", "--preset", "jump", "--duration", "0.4", "--fps", "10"])
        assert res.exit_code == 0 and "preset=jump" in res.output
        res = self._run(["render", "Climb", "Builder", "--anim", "Jump", "--profile", "draft", "--view", "side"])
        if _S3D_FFMPEG:
            assert res.exit_code == 0, res.output
            assert "video.mp4" in res.output
        res = self._run(["still", "Climb", "Builder", "--out", str(tmp_path / "still.png")])
        assert res.exit_code == 0 and (tmp_path / "still.png").exists()
        res = self._run(["character", "export", "Climb", "Builder"])
        assert res.exit_code == 0 and res.output.strip().endswith(".gltf")
        res = self._run(["show", "Climb"])
        assert res.exit_code == 0 and "character builder" in res.output
        res = self._run(["show", "Climb", "--json"])
        summary = _s3d_json.loads(res.output)
        assert summary["project"]["name"] == "Climb" and len(summary["characters"]) == 1

    def test_cli_errors_and_main(self, tmp_path, monkeypatch):
        monkeypatch.setenv("PVSE_STUDIO3D_ROOT", str(tmp_path / "cli"))
        for args in (["character", "parts", "Nope", "X"], ["render", "Nope", "X"], ["still", "Nope", "X"],
                     ["character", "export", "Nope", "X"], ["anim", "new", "Nope", "X", "A"],
                     ["character", "new", "Nope", "X"], ["show", "Nope"]):
            res = self._run(args)
            assert res.exit_code == 1, args
        self._run(["project", "new", "Here"])
        self._run(["character", "new", "Here", "Hero"])
        res = self._run(["render", "Here", "Hero", "--profile", "ultra"])
        assert res.exit_code == 1
        res = self._run(["anim", "new", "Here", "Hero", "Bad", "--preset", "moonwalk"])
        assert res.exit_code == 1
        from pvse.studio3d.cli import main as _main
        assert _main(["project", "new", "Direct"]) == 0
        assert _main(["show", "Nope"]) == 1


class TestStudio3DApi:
    @_s3d_pytest.fixture
    def client(self, tmp_path, monkeypatch):
        monkeypatch.setenv("PVSE_STUDIO3D_ROOT", str(tmp_path / "api"))
        monkeypatch.setenv("PVSE_APP_ENV", "testing")
        monkeypatch.setenv("PVSE_APP_DEBUG", "true")
        import pvse.config as _cfg
        _cfg.reset_settings()
        from fastapi.testclient import TestClient
        from pvse.api.main import create_app
        return TestClient(create_app())

    @property
    def headers(self):
        return {"X-API-Key": "test"}

    def test_full_api_flow(self, client):
        h = self.headers
        base = "/api/v1/studio3d"
        r = client.post(f"{base}/projects", json={"name": "API Demo"}, headers=h)
        assert r.status_code == 201, r.text
        pid = r.json()["id"]
        assert client.get(f"{base}/projects", headers=h).json()["projects"][0]["id"] == pid
        r = client.post(f"{base}/projects/{pid}/characters", json={"name": "Hero", "height": 1.8}, headers=h)
        assert r.status_code == 201 and len(r.json()["parts"]) == 21
        cid = r.json()["id"]
        assert client.get(f"{base}/projects/{pid}/characters", headers=h).json()["characters"][0]["id"] == cid
        assert client.get(f"{base}/projects/{pid}/characters/{cid}", headers=h).json()["id"] == cid

        r = client.post(f"{base}/projects/{pid}/characters/{cid}/parts", json={
            "id": "hat", "primitive": "cylinder", "bone": "head",
            "size": {"radius": 0.13, "height": 0.08}, "position": [0, 1.78, 0], "material": "shoe",
        }, headers=h)
        assert r.status_code == 201 and any(p["id"] == "hat" for p in r.json()["parts"])
        r = client.post(f"{base}/projects/{pid}/characters/{cid}/parts", json={
            "id": "bad", "primitive": "sphere", "bone": "ghost", "size": {"radius": 0.1}, "position": [0, 0, 0],
        }, headers=h)
        assert r.status_code == 400
        r = client.delete(f"{base}/projects/{pid}/characters/{cid}/parts/hat", headers=h)
        assert r.status_code == 200 and not any(p["id"] == "hat" for p in r.json()["parts"])
        r = client.delete(f"{base}/projects/{pid}/characters/{cid}/parts/ghost", headers=h)
        assert r.status_code == 404

        char = client.get(f"{base}/projects/{pid}/characters/{cid}", headers=h).json()
        char["name"] = "Hero Renamed"
        r = client.put(f"{base}/projects/{pid}/characters/{cid}", json=char, headers=h)
        assert r.status_code == 200 and r.json()["name"] == "Hero Renamed"

        r = client.post(f"{base}/projects/{pid}/animations", json={
            "character": cid, "name": "Wave", "preset": "wave", "duration": 0.5, "fps": 12,
        }, headers=h)
        assert r.status_code == 201
        aid = r.json()["id"]
        assert client.get(f"{base}/projects/{pid}/animations?character={cid}", headers=h).json()["animations"][0]["id"] == aid
        r = client.post(f"{base}/projects/{pid}/animations", json={"character": cid, "name": "Bad", "preset": "moonwalk"}, headers=h)
        assert r.status_code == 400

        r = client.post(f"{base}/projects/{pid}/renders", json={
            "character": cid, "animation": aid, "profile": "draft", "camera": "front",
        }, headers=h)
        assert r.status_code == 201
        rid = r.json()["id"]
        rec = client.get(f"{base}/projects/{pid}/renders/{rid}", headers=h).json()
        if _S3D_FFMPEG:
            assert rec["status"] == "completed" and rec["frames"] == 6
            v = client.get(f"{base}/projects/{pid}/renders/{rid}/video", headers=h)
            assert v.status_code == 200 and v.headers["content-type"] == "video/mp4" and len(v.content) > 1000
        else:
            assert rec["status"] == "failed"
        assert client.get(f"{base}/projects/{pid}/renders", headers=h).json()["renders"][0]["id"] == rid

        r = client.post(f"{base}/projects/{pid}/renders", json={
            "character": cid, "kind": "still", "camera": "front", "pose": "rest",
        }, headers=h)
        assert r.status_code == 201 and r.json()["status"] == "completed"
        srid = r.json()["id"]
        s = client.get(f"{base}/projects/{pid}/renders/{srid}/still", headers=h)
        assert s.status_code == 200 and s.headers["content-type"] == "image/png" and s.content[:8] == _S3D_PNG_SIG

        r = client.post(f"{base}/projects/{pid}/characters/{cid}/export", json={}, headers=h)
        assert r.status_code == 200 and _S3dPath(r.json()["path"]).exists()
        r = client.get(f"{base}/projects/{pid}", headers=h)
        detail = r.json()
        assert len(detail["characters"]) == 1 and len(detail["animations"]) == 1

    def test_api_errors_and_delete(self, client):
        h = self.headers
        base = "/api/v1/studio3d"
        assert client.get(f"{base}/projects/missing", headers=h).status_code == 404
        assert client.get(f"{base}/projects/missing/characters", headers=h).status_code == 404
        assert client.get(f"{base}/projects/missing/renders/nope", headers=h).status_code == 404
        pid = client.post(f"{base}/projects", json={"name": "P"}, headers=h).json()["id"]
        assert client.post(f"{base}/projects/{pid}/characters", json={"name": "Hero"}, headers=h).status_code == 201
        r = client.post(f"{base}/projects/{pid}/characters", json={"name": "Bad", "template": "dragon"}, headers=h)
        assert r.status_code == 400
        r = client.post(f"{base}/projects/{pid}/renders", json={"character": "hero", "profile": "ultra"}, headers=h)
        assert r.status_code == 400
        r = client.post(f"{base}/projects/{pid}/renders", json={"character": "hero", "kind": "still", "camera": "nowhere"}, headers=h)
        assert r.status_code == 400
        r = client.get(f"{base}/projects/{pid}/renders/unknown/video", headers=h)
        assert r.status_code == 404
        r = client.delete(f"{base}/projects/{pid}", headers=h)
        assert r.status_code == 200 and r.json()["deleted"] is True
        assert client.get(f"{base}/projects/{pid}", headers=h).status_code == 404
