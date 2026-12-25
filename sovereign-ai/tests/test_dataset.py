import pytest

from sovereign.config import ConfigError, Settings
from sovereign.dataset import (
    LABELS,
    Example,
    build_prompt,
    dataset_digest,
    load_cache,
    load_data,
    parse_answer,
    save_cache,
    split_subset,
    synthetic_examples,
)


def _settings(tmp_path, **kw):
    base = dict(
        data_dir=tmp_path / "data",
        model_dir=tmp_path / "models",
        output_dir=tmp_path / "out",
        subset_size=20, train_size=16, val_size=4, eval_size=5,
    )
    base.update(kw)
    return Settings(**base)


class TestExample:
    def test_bad_label_rejected(self):
        with pytest.raises(ConfigError):
            Example(pubid="x", question="q", context="", long_answer="", label="perhaps")

    def test_round_trip(self):
        ex = Example(pubid="p1", question="Q?", context="ctx", long_answer="la", label="yes")
        assert Example.from_dict(ex.to_dict()) == ex


class TestParseAnswer:
    @pytest.mark.parametrize(
        "raw,expected",
        [
            ("yes", "yes"),
            ("Yes.", "yes"),
            (" no\n", "no"),
            ("MAYBE!", "maybe"),
            ("I think yes", "unknown"),
            ("", "unknown"),
        ],
    )
    def test_parse(self, raw, expected):
        assert parse_answer(raw) == expected


class TestSynthetic:
    def test_deterministic(self):
        a = synthetic_examples(50, seed=7)
        b = synthetic_examples(50, seed=7)
        assert a == b
        assert len(a) == 50
        assert all(ex.label in LABELS for ex in a)

    def test_different_seeds_differ(self):
        assert synthetic_examples(50, seed=1) != synthetic_examples(50, seed=2)


class TestSplit:
    def test_sizes_and_disjoint(self):
        pool = synthetic_examples(100, seed=3)
        train, val = split_subset(pool, 80, 20, seed=42)
        assert len(train) == 80 and len(val) == 20
        assert {e.pubid for e in train}.isdisjoint({e.pubid for e in val})

    def test_deterministic(self):
        pool = synthetic_examples(100, seed=3)
        assert split_subset(pool, 80, 20, 42) == split_subset(pool, 80, 20, 42)

    def test_oversize_request_fails(self):
        with pytest.raises(ConfigError):
            split_subset(synthetic_examples(10, seed=1), 8, 8, seed=1)


class TestCache:
    def test_round_trip(self, tmp_path):
        s = _settings(tmp_path)
        subset = synthetic_examples(20, seed=5)
        evals = synthetic_examples(5, seed=6)
        save_cache(s, subset, evals)
        got_subset, got_eval = load_cache(s)
        assert got_subset == subset
        assert got_eval == evals

    def test_missing_cache_fails_closed(self, tmp_path):
        s = _settings(tmp_path, offline=True)
        with pytest.raises(ConfigError):
            load_cache(s)

    def test_load_data_offline_uses_cache(self, tmp_path):
        s = _settings(tmp_path, offline=True)
        save_cache(s, synthetic_examples(20, seed=5), synthetic_examples(5, seed=6))
        train, val, evals = load_data(s)
        assert (len(train), len(val), len(evals)) == (16, 4, 5)

    def test_load_data_offline_no_cache_fails_closed(self, tmp_path):
        s = _settings(tmp_path, offline=True)
        with pytest.raises(ConfigError):
            load_data(s)


class TestPromptAndDigest:
    def test_prompt_contains_question_and_instruction(self):
        ex = Example(pubid="p", question="Is X effective?", context="ctx", long_answer="", label="no")
        prompt = build_prompt(ex)
        assert "Is X effective?" in prompt
        assert "yes, no, or maybe" in prompt
        assert "ctx" in prompt

    def test_digest_stable(self):
        a = synthetic_examples(10, seed=9)
        assert dataset_digest(a) == dataset_digest(list(a))
        assert dataset_digest(a) != dataset_digest(synthetic_examples(10, seed=10))
