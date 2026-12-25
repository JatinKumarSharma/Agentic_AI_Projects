import json

import pytest

from sovereign.backends import DummyBackend, make_backend
from sovereign.config import ConfigError, Settings
from sovereign.dataset import synthetic_examples
from sovereign.evaluate import main, run_eval, write_report


def _settings(tmp_path, **kw):
    base = dict(
        data_dir=tmp_path / "data",
        model_dir=tmp_path / "models",
        output_dir=tmp_path / "out",
        subset_size=20, train_size=16, val_size=4, eval_size=5,
    )
    base.update(kw)
    return Settings(**base)


class TestDummyBackend:
    def test_deterministic_across_instances(self):
        prompt = "Question: is X effective?\n\nAnswer:"
        a = DummyBackend().answer(prompt, 8)
        b = DummyBackend().answer(prompt, 8)
        assert a.text == b.text
        assert a.completion_tokens == 1
        assert a.latency_ms >= 0.0

    def test_make_backend(self, tmp_path):
        s = _settings(tmp_path)
        assert isinstance(make_backend(s, "dummy"), DummyBackend)
        with pytest.raises(ConfigError):
            make_backend(s, "nope")


class TestRunEval:
    def test_report_shape_and_file(self, tmp_path):
        s = _settings(tmp_path)
        examples = synthetic_examples(60, seed=11)
        report = run_eval(DummyBackend(), examples, s, "smoke")
        assert report["tag"] == "smoke"
        assert report["backend"] == "dummy"
        assert report["eval"]["n"] == 60
        cls = report["metrics"]["classification"]
        assert 0.0 <= cls["accuracy"] <= 1.0
        assert set(cls["per_class"]) == {"yes", "no", "maybe"}
        lat = report["metrics"]["latency"]
        assert lat["count"] == 60
        assert 0 <= lat["p50_ms"] <= lat["p95_ms"] <= lat["p99_ms"] <= lat["max_ms"]
        assert report["metrics"]["throughput"]["tokens_per_second"] > 0
        assert len(report["predictions"]) == 60
        assert report["config"]["seed"] == s.seed

        path = write_report(s, report)
        assert path.exists()
        loaded = json.loads(path.read_text(encoding="utf-8"))
        assert loaded["eval"]["n"] == 60
        assert not list(s.output_dir.glob("*.tmp")), "no temp files left behind"

    def test_deterministic_accuracy(self, tmp_path):
        s = _settings(tmp_path)
        examples = synthetic_examples(100, seed=3)
        r1 = run_eval(DummyBackend(), examples, s, "a")
        r2 = run_eval(DummyBackend(), examples, s, "b")
        assert (
            r1["metrics"]["classification"]["accuracy"]
            == r2["metrics"]["classification"]["accuracy"]
        )
        assert [p["prediction"] for p in r1["predictions"]] == [
            p["prediction"] for p in r2["predictions"]
        ]

    def test_empty_eval_fails_closed(self, tmp_path):
        s = _settings(tmp_path)
        with pytest.raises(ConfigError):
            run_eval(DummyBackend(), [], s, "empty")


class TestCli:
    def test_synthetic_smoke(self, tmp_path, monkeypatch, capsys):
        monkeypatch.setenv("SOVEREIGN_OUTPUT_DIR", str(tmp_path / "out"))
        monkeypatch.setenv("SOVEREIGN_DATA_DIR", str(tmp_path / "data"))
        monkeypatch.setenv("SOVEREIGN_MODEL_DIR", str(tmp_path / "models"))
        rc = main(["--backend", "dummy", "--synthetic", "50", "--tag", "smoke"])
        assert rc == 0
        out = capsys.readouterr().out
        assert "accuracy=" in out and "p99=" in out and "report:" in out
        reports = list((tmp_path / "out").glob("*_smoke.json"))
        assert len(reports) == 1
