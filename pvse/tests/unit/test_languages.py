"""Language registry, multilingual text checks and preferences API."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient

from pvse import languages
from pvse.api.main import create_app
from pvse.colony.checks import normalise_text, word_count
from pvse.production.models import ProductionRequest
from pvse.production.scriptwriter import generate_script
from pvse.production.vector_line import QUESTIONS, VectorBrief, _fallback_beats, build_vector_line


def test_requested_languages_are_registered_with_scripts_and_directions():
    codes = {item["code"] for item in languages.language_catalog()}
    for code in (
        "en", "fr", "es", "hi", "de", "ja", "zh", "ru", "pl", "sv", "bn", "te", "ta", "gu",
        "mr", "pa", "as", "kn", "ml", "ar", "lus", "nag", "bho",
    ):
        assert code in codes
    assert languages.is_rtl("ar")
    assert languages.is_cjk("zh")
    assert not languages.is_rtl("hi")
    assert "Noto Sans Devanagari" in languages.font_stack_for("hi")


def test_unknown_bcp47_language_is_accepted():
    assert languages.normalise_code("pt-BR") == "pt"
    assert languages.normalise_code("xx-YY") == "xx-yy"
    assert languages.resolve_language("xx-YY").code == "xx-yy"
    assert languages.is_valid_language_tag("sw-KE")


def test_unicode_word_count_and_normalisation():
    assert word_count("नमस्ते दुनिया आज") == 3
    assert word_count("こんにちは世界") >= 1
    assert normalise_text("Café, déjà vu!") == "café déjà vu"
    assert normalise_text("नमस्ते दुनिया") == "नमस्ते दुनिया"
    assert languages.text_units("这是一个测试", "zh") == 3
    assert languages.clip_text("这是一个很长的测试句子", 3, "zh") == "这是一个很长"


def test_fallback_beats_work_for_cjk_and_hindi():
    zh = _fallback_beats("一座五层住宅从地基到屋顶的建造过程", 5, "zh")
    assert len(zh) == 5 and all(zh)
    hi = _fallback_beats("एक पांच मंजिला घर नींव से छत तक बनता है और हर चरण दिखाई देता है", 4, "hi")
    assert len(hi) == 4 and all(hi)


def test_scriptwriter_and_vector_brief_carry_language():
    req = ProductionRequest(idea="A short film about solar power.", duration_seconds=12, language="hi")
    script, _provider = generate_script(req, None)
    assert all(scene.language == "hi" for scene in script.scenes)
    brief = VectorBrief(idea="Solar power on a school roof", duration_seconds=16, language="ja")
    assert brief.language == "ja"


def test_language_endpoints_and_preferences_round_trip(tmp_path, monkeypatch):
    settings_file = tmp_path / "settings.json"
    monkeypatch.setenv("PVSE_SETTINGS_FILE", str(settings_file))
    monkeypatch.setenv("PVSE_DATA_DIR", str(tmp_path / "data"))
    app = create_app()
    with TestClient(app, base_url="http://127.0.0.1:8000") as client:
        listed = client.get("/api/v1/languages")
        assert listed.status_code == 200
        assert any(item["code"] == "as" for item in listed.json()["languages"])
        saved = client.put(
            "/api/v1/settings/preferences",
            json={"ui_language": "fr", "video_language": "ta"},
        )
        assert saved.status_code == 200
        assert saved.json()["ui_language"] == "fr"
        assert saved.json()["video_language"] == "ta"
        again = client.get("/api/v1/settings/preferences")
        assert again.json()["video_language"] == "ta"
        assert json.loads(settings_file.read_text(encoding="utf-8"))["preferences"]["ui_language"] == "fr"
        bad = client.put("/api/v1/settings/preferences", json={"ui_language": "!!", "video_language": "en"})
        assert bad.status_code == 400


def test_vector_line_exposes_language_question():
    line = build_vector_line()
    layers = {layer["id"]: layer for layer in line.questions}
    keys = [q["key"] for q in layers["story"]["questions"]]
    assert "language" in keys
    assert len(QUESTIONS) > 0


def test_requested_languages_scene_design_eval(tmp_path):
    """Eval set: every requested language renders titles/subtitles with its script and font."""
    from pvse.production.design import design_scene_assets
    from pvse.production.models import SceneSpec

    samples = {
        "en": "Solar panels on the school roof",
        "fr": "Des panneaux solaires sur le toit",
        "es": "Paneles solares en el techo",
        "hi": "स्कूल की छत पर सोलर पैनल",
        "de": "Solarpaneele auf dem Schuldach",
        "ja": "学校の屋根に太陽光パネル",
        "zh": "学校屋顶上的太阳能板",
        "ru": "Солнечные панели на крыше",
        "pl": "Panele słoneczne na dachu",
        "sv": "Solpaneler på skolans tak",
        "bn": "স্কুলের ছাদে সৌর প্যানেল",
        "te": "పాఠశాల పైకప్పుపై సౌర ప్యానెల్లు",
        "ta": "பள்ளி கூரையில் சூரிய தகடுகள்",
        "gu": "શાળાની છત પર સૌર પેનલ",
        "mr": "शाळेच्या छतावर सौर पॅनेल",
        "pa": "ਸਕੂਲ ਦੀ ਛੱਤ ਉੱਤੇ ਸੋਲਰ ਪੈਨਲ",
        "as": "বিদ্যালয়ৰ চালিত সৌৰ পেনেল",
        "kn": "ಶಾಲೆಯ ಛಾವಣಿಯ ಮೇಲೆ ಸೌರ ಪ್ಯಾನೆಲ್",
        "ml": "സ്കൂൾ മേൽക്കൂരയിൽ സോളാർ പാനലുകൾ",
        "ar": "ألواح شمسية على سطح المدرسة",
        "lus": "School chungah solar panel",
        "nag": "School roof solar panel",
        "bho": "स्कूल के छत पर सोलर पैनल",
    }
    passed = 0
    for code, text in samples.items():
        scene = SceneSpec(
            index=0,
            title=text[:24],
            on_screen_text=text,
            narration=text,
            duration_seconds=4,
            language=code,
        )
        assets = design_scene_assets(scene, "16:9", "cinematic", 1, tmp_path / code)
        svg = "\n".join(str(value) for value in assets.values() if isinstance(value, str))
        for path in (tmp_path / code).rglob("*.svg"):
            svg += path.read_text()
        assert text.split()[0] in svg or text[:6] in svg
        if languages.is_rtl(code):
            assert 'direction="rtl"' in svg or 'text-anchor="end"' in svg
        if languages.resolve_language(code).script != "Latin":
            assert "Noto" in svg or "DejaVu" in svg
        passed += 1
    assert passed == len(samples) == 23


async def test_production_pipeline_renders_requested_language(monkeypatch, tmp_path):
    import asyncio

    from pvse.production import pipeline as pipeline_mod
    from pvse.production import store as store_mod

    store = store_mod.ProductionStore(tmp_path / "pvse.db")
    pipe = pipeline_mod.ProductionPipeline(store, tmp_path)
    monkeypatch.setattr(pipeline_mod, "detect_text_providers", lambda *a, **k: [])
    captured: dict[str, object] = {}

    async def fake_render(props, workspace, output_path, on_progress=None, timeout=900.0):
        captured["props"] = props
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(b"fake video")
        return output_path

    monkeypatch.setattr(pipeline_mod, "render_props", fake_render)
    request = ProductionRequest(
        idea="स्कूल की छत पर सोलर पैनल लगाने की प्रक्रिया चरण दर चरण दिखाई जाती है।",
        duration_seconds=12,
        language="hi",
    )
    record = await pipe.submit(request)
    await asyncio.gather(*list(pipe._tasks))

    done = store.get(record["id"])
    assert done["status"] == "completed"
    scenes = done["scenes_json"]
    assert scenes
    assert all(scene.get("language") == "hi" for scene in scenes)
    rendered = json.dumps(
        {"vsdl": done["vsdl_json"], "props": captured.get("props")}, ensure_ascii=False, default=str
    )
    assert any("\u0900" <= ch <= "\u097f" for ch in rendered)
    store.close()
