"""Offline tests for int8 quantization + benchmark (tiny local model)."""

import json

import pytest

from sovereign.backends import HFBackend
from sovereign.benchmark import run_benchmark
from sovereign.config import ConfigError, Settings
from sovereign.dataset import synthetic_examples
from sovereign.evaluate import write_report
from sovereign.quantize import dir_size_bytes, load_quantized, quantize_int8, save_quantized
from tests.test_train import _make_tiny_model_dir


def _settings(tmp_path, **kw):
    base = dict(
        data_dir=tmp_path / "data",
        model_dir=tmp_path / "models",
        output_dir=tmp_path / "out",
        subset_size=20, train_size=16, val_size=4, eval_size=5,
        max_context_chars=200,
        offline=True,
    )
    base.update(kw)
    return Settings(**base)


class TestQuantize:
    def test_linear_layers_become_quantized(self, tmp_path):
        import torch
        from transformers import AutoModelForCausalLM

        model_dir = _make_tiny_model_dir(tmp_path)
        model = AutoModelForCausalLM.from_pretrained(model_dir, dtype=torch.float32,
                                                     local_files_only=True)
        q = quantize_int8(model)
        quantized_linears = [
            m for m in q.modules()
            if m.__class__.__name__ in {"LinearDynamic", "LinearPackedParams"}
        ]
        assert quantized_linears, "expected quantized linear modules after quantization"

    def test_save_load_round_trip(self, tmp_path):
        import torch
        from transformers import AutoModelForCausalLM

        model_dir = _make_tiny_model_dir(tmp_path)
        model = AutoModelForCausalLM.from_pretrained(model_dir, dtype=torch.float32,
                                                     local_files_only=True)
        q = quantize_int8(model)
        out = save_quantized(q, tmp_path / "q")
        assert out.exists() and out.stat().st_size > 0
        fresh = quantize_int8(
            AutoModelForCausalLM.from_pretrained(model_dir, dtype=torch.float32,
                                                 local_files_only=True)
        )
        load_quantized(fresh, out)

    def test_dir_size_bytes(self, tmp_path):
        model_dir = _make_tiny_model_dir(tmp_path)
        assert dir_size_bytes(model_dir) > 0
        single = model_dir / "config.json"
        assert dir_size_bytes(single) == single.stat().st_size


class TestHFBackendQuantized:
    def test_quantized_backend_answers_offline(self, tmp_path):
        model_dir = _make_tiny_model_dir(tmp_path)
        s = _settings(tmp_path)
        backend = HFBackend(s, model_path=model_dir, quantized=True)
        assert backend.name.endswith("+int8")
        gen = backend.answer("Question?\n\nAnswer:", 4)
        assert isinstance(gen.text, str)
        assert gen.latency_ms >= 0

    def test_quantized_with_adapter_fails_closed(self, tmp_path):
        model_dir = _make_tiny_model_dir(tmp_path)
        s = _settings(tmp_path)
        with pytest.raises(ConfigError, match="base model only"):
            HFBackend(s, model_path=model_dir, adapter_path="x", quantized=True)


class TestBenchmark:
    def test_report_shape_and_deltas(self, tmp_path):
        model_dir = _make_tiny_model_dir(tmp_path)
        s = _settings(tmp_path)
        examples = synthetic_examples(8, seed=7)
        report = run_benchmark(s, model_dir, examples, "q-smoke",
                               quant_out=tmp_path / "q-out")
        assert report["kind"] == "quant-benchmark"
        assert set(report["runs"]) == {"fp32", "int8"}
        assert report["runs"]["fp32"]["eval"]["n"] == 8
        assert report["runs"]["int8"]["backend"].endswith("+int8")
        q = report["deltas"]["quality"]
        assert set(q) == {"baseline_accuracy", "candidate_accuracy", "absolute_delta", "relative_delta"}
        lat = report["deltas"]["latency_and_throughput"]
        assert set(lat) == {"p95_ms", "p99_ms", "tokens_per_second"}
        assert report["deltas"]["size_bytes"]["int8_state_dict"] > 0
        assert (tmp_path / "q-out" / "quantized-state-dict.pt").exists()

        path = write_report(s, report)
        loaded = json.loads(path.read_text(encoding="utf-8"))
        assert loaded["kind"] == "quant-benchmark"
        assert loaded["runs"]["fp32"]["metrics"]["classification"]["n"] == 8
