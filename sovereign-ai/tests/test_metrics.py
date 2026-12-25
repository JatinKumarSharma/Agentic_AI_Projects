import pytest

from sovereign.metrics import (
    classification_metrics,
    latency_stats,
    quality_delta,
    throughput_stats,
)


class TestClassification:
    def test_perfect(self):
        m = classification_metrics(["yes", "no", "maybe"], ["yes", "no", "maybe"])
        assert m["accuracy"] == 1.0
        assert m["macro_f1"] == 1.0
        assert m["unknown_predictions"] == 0

    def test_known_confusion(self):
        # true: yes yes no ; pred: yes no no
        m = classification_metrics(["yes", "yes", "no"], ["yes", "no", "no"])
        assert m["accuracy"] == round(2 / 3, 4)
        yes = m["per_class"]["yes"]
        assert yes["precision"] == 1.0
        assert yes["recall"] == 0.5
        assert yes["f1"] == round(2 / 3, 4)
        assert yes["support"] == 2
        assert m["confusion"]["yes"]["no"] == 1

    def test_unknown_counts_as_error_not_label(self):
        m = classification_metrics(["yes", "no"], ["unknown", "no"])
        assert m["accuracy"] == 0.5
        assert m["unknown_predictions"] == 1

    def test_length_mismatch_and_empty(self):
        with pytest.raises(ValueError):
            classification_metrics(["yes"], ["yes", "no"])
        with pytest.raises(ValueError):
            classification_metrics([], [])


class TestLatency:
    def test_percentiles(self):
        stats = latency_stats([float(i) for i in range(1, 101)])
        assert stats["count"] == 100
        assert stats["p50_ms"] == 50.5
        assert stats["p95_ms"] == 95.05
        assert stats["p99_ms"] == 99.01
        assert stats["min_ms"] == 1.0 and stats["max_ms"] == 100.0
        assert stats["mean_ms"] == 50.5

    def test_single_sample(self):
        stats = latency_stats([7.5])
        assert stats["p99_ms"] == 7.5 and stats["count"] == 1

    def test_empty_fails(self):
        with pytest.raises(ValueError):
            latency_stats([])


class TestThroughput:
    def test_tokens_per_second(self):
        t = throughput_stats(100, 4.0)
        assert t["tokens_per_second"] == 25.0
        assert t["completion_tokens"] == 100

    def test_zero_seconds_fails(self):
        with pytest.raises(ValueError):
            throughput_stats(10, 0.0)


class TestQualityDelta:
    def test_delta(self):
        d = quality_delta(0.6, 0.75)
        assert d["absolute_delta"] == 0.15
        assert d["relative_delta"] == 0.25

    def test_zero_baseline(self):
        d = quality_delta(0.0, 0.5)
        assert d["relative_delta"] == 0.0
