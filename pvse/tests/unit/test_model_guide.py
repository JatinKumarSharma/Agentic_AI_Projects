"""Unit: model, hardware and Kaggle setup guide data."""

from __future__ import annotations

from pathlib import Path

from pvse.production import model_guide


def test_local_specs_cover_sizes_and_recommended_minimum() -> None:
    specs = model_guide.model_guide()["local_models"]
    assert [spec["id"] for spec in specs] == [
        "3-4b-dense",
        "7-8b-dense",
        "14b-dense",
        "30-32b-moe",
        "70b-dense",
    ]
    ram = [spec["min_ram_gb"] for spec in specs]
    assert ram == sorted(ram)
    recommended = [spec for spec in specs if spec["recommended"]]
    assert len(recommended) == 1
    assert recommended[0]["id"] == "7-8b-dense"
    assert recommended[0]["min_ram_gb"] == 16
    assert recommended[0]["recommended_vram_gb"] == 8


def test_dense_and_sparse_guidance() -> None:
    guide = model_guide.model_guide()
    specs = guide["local_models"]
    assert any(spec["kind"] == "dense" for spec in specs)
    assert any(spec["kind"] == "sparse" for spec in specs)
    dvs = guide["dense_vs_sparse"]
    assert "every parameter" in dvs["dense"].lower()
    assert "experts" in dvs["sparse"].lower()
    assert "8–16 GB" in dvs["rule_of_thumb"]


def test_one_or_two_models_and_api_minimum() -> None:
    guide = model_guide.model_guide()
    assert guide["one_model_enough"] is True
    assert guide["two_models"]["one_is_enough"] is True
    assert "Routing" in guide["two_models"]["summary"]
    api_min = guide["api_minimum"]
    assert api_min["gpu_required"] is False
    assert api_min["ram_gb"] == 4
    assert api_min["disk_gb"] == 1
    assert "OmniRouter" in api_min["free_providers"]
    assert "OpenAI" in api_min["paid_providers"]


def test_kaggle_key_steps() -> None:
    kaggle = model_guide.model_guide()["kaggle"]
    assert kaggle["settings_url"] == "https://www.kaggle.com/settings/api"
    assert kaggle["weekly_gpu_hours"] == 30
    assert kaggle["file"] == "kaggle.json"
    steps = " ".join(kaggle["steps"])
    assert "Create New Token" in steps
    assert "kaggle.json" in steps
    assert "GPU & offload" in steps
    assert "kaggle.json" in kaggle["note"] or "computer" in kaggle["note"]


def test_static_guide_page_ships_with_app() -> None:
    page = Path(__file__).resolve().parents[2] / "pvse-studio" / "public" / "setup-guide.html"
    html = page.read_text(encoding="utf-8")
    assert model_guide.GUIDE_PAGE == "/setup-guide.html"
    for needle in (
        'id="kaggle"',
        "30 free GPU hours",
        "Create New Token",
        "Dense vs sparse",
        "7–8 B dense",
        "table-wrap",
    ):
        assert needle in html
