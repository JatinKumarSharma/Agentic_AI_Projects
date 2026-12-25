"""Offline tests for fetch_pubmedqa using a fake `datasets` module."""

import sys
import types

import pytest

from sovereign.config import ConfigError, Settings
from sovereign.dataset import (
    Example,
    dataset_digest,
    fetch_pubmedqa,
    load_cache,
    load_data,
)


def _fake_rows(n, prefix, labels=("yes", "no", "maybe")):
    rows = []
    for i in range(n):
        rows.append(
            {
                "pubid": f"{prefix}-{i}",
                "question": f"Question {i}?",
                "context": {"contexts": [f"Context for {i}."], "labels": ["x"], "meshes": []},
                "long_answer": f"Long answer {i}.",
                "final_decision": labels[i % len(labels)],
            }
        )
    return rows


@pytest.fixture
def fake_datasets(monkeypatch):
    """Install a fake `datasets` module whose load_dataset streams fake rows."""
    calls = []

    def load_dataset(dataset_id, config, split="train", streaming=False):
        assert streaming is True
        calls.append((dataset_id, config))
        if config == "pqa_artificial":
            return iter(_fake_rows(5000, "art"))
        if config == "pqa_labeled":
            return iter(_fake_rows(50, "lbl"))
        raise AssertionError(f"unexpected config {config}")

    module = types.ModuleType("datasets")
    module.load_dataset = load_dataset
    monkeypatch.setitem(sys.modules, "datasets", module)
    return calls


def _settings(tmp_path, **kw):
    base = dict(
        data_dir=tmp_path / "data",
        model_dir=tmp_path / "models",
        output_dir=tmp_path / "out",
        subset_size=50, train_size=40, val_size=10, eval_size=20, seed=42,
    )
    base.update(kw)
    return Settings(**base)


class TestFetch:
    def test_fetch_selects_deterministic_subset(self, tmp_path, fake_datasets):
        s = _settings(tmp_path)
        subset1, eval1 = fetch_pubmedqa(s)
        assert len(subset1) == 50 and len(eval1) == 20
        # second fetch with refresh -> same selection (same seed)
        s2 = _settings(tmp_path, dataset_refresh=True)
        subset2, eval2 = fetch_pubmedqa(s2)
        assert [e.pubid for e in subset1] == [e.pubid for e in subset2]
        assert dataset_digest(subset1) == dataset_digest(subset2)
        # eval comes from the labeled config only
        assert all(e.pubid.startswith("lbl-") for e in eval1)
        assert all(e.pubid.startswith("art-") for e in subset1)
        assert ("qiaojin/PubMedQA", "pqa_artificial") in fake_datasets
        assert ("qiaojin/PubMedQA", "pqa_labeled") in fake_datasets

    def test_different_seed_selects_differently(self, tmp_path, fake_datasets):
        subset_a, _ = fetch_pubmedqa(_settings(tmp_path, seed=1))
        subset_b, _ = fetch_pubmedqa(_settings(tmp_path, seed=2, dataset_refresh=True))
        assert {e.pubid for e in subset_a} != {e.pubid for e in subset_b}

    def test_cache_written_and_used(self, tmp_path, fake_datasets):
        s = _settings(tmp_path)
        fetch_pubmedqa(s)
        assert s.dataset_cache.exists()
        # load_data now uses the cache without touching `datasets`
        fake_datasets.clear()
        train, val, evals = load_data(s)
        assert (len(train), len(val), len(evals)) == (40, 10, 20)
        assert fake_datasets == [], "cache path must not call load_dataset"

    def test_offline_without_cache_fails_closed(self, tmp_path, fake_datasets):
        s = _settings(tmp_path, offline=True)
        with pytest.raises(ConfigError):
            fetch_pubmedqa(s)

    def test_offline_with_cache_loads(self, tmp_path, fake_datasets):
        s = _settings(tmp_path)
        fetch_pubmedqa(s)
        fake_datasets.clear()
        s_off = _settings(tmp_path, offline=True)
        subset, evals = fetch_pubmedqa(s_off)
        assert len(subset) == 50 and len(evals) == 20
        assert fake_datasets == []

    def test_refresh_ignores_cache(self, tmp_path, fake_datasets):
        s = _settings(tmp_path)
        fetch_pubmedqa(s)
        fake_datasets.clear()
        train, val, evals = load_data(_settings(tmp_path, dataset_refresh=True))
        assert len(fake_datasets) > 0, "refresh must re-fetch"
        assert (len(train), len(val), len(evals)) == (40, 10, 20)

    def test_oversize_subset_fails_closed(self, tmp_path, fake_datasets):
        s = _settings(tmp_path, subset_size=10_000, train_size=9_000, val_size=1_000)
        with pytest.raises(ConfigError):
            fetch_pubmedqa(s)

    def test_row_conversion_fields(self, tmp_path, fake_datasets):
        s = _settings(tmp_path)
        subset, evals = fetch_pubmedqa(s)
        ex = subset[0]
        assert ex.question.startswith("Question ")
        assert ex.context.startswith("Context for ")
        assert ex.label in ("yes", "no", "maybe")
        assert isinstance(ex, Example)
