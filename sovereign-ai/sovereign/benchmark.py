"""Quantization + serving benchmark: fp32 vs dynamic-int8 on the same eval set.

Usage:
    python -m sovereign.benchmark --model-path models/Qwen3-0.6B --eval-size 1000 --tag quant-int8

Writes one report JSON containing both runs plus quality/latency/size deltas.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .backends import HFBackend
from .config import ConfigError, Settings, load_settings
from .dataset import load_data, synthetic_examples
from .evaluate import run_eval, write_report
from .metrics import quality_delta
from .quantize import dir_size_bytes, save_quantized


def _latency_delta(fp32: dict, int8: dict) -> dict:
    return {
        "p95_ms": {
            "fp32": fp32["latency"]["p95_ms"],
            "int8": int8["latency"]["p95_ms"],
            "speedup": round(fp32["latency"]["p95_ms"] / max(int8["latency"]["p95_ms"], 1e-9), 4),
        },
        "p99_ms": {
            "fp32": fp32["latency"]["p99_ms"],
            "int8": int8["latency"]["p99_ms"],
            "speedup": round(fp32["latency"]["p99_ms"] / max(int8["latency"]["p99_ms"], 1e-9), 4),
        },
        "tokens_per_second": {
            "fp32": fp32["throughput"]["tokens_per_second"],
            "int8": int8["throughput"]["tokens_per_second"],
            "speedup": round(
                int8["throughput"]["tokens_per_second"] / max(fp32["throughput"]["tokens_per_second"], 1e-9),
                4,
            ),
        },
    }


def run_benchmark(settings: Settings, model_path: str | Path, examples, tag: str,
                  quant_out: Path | None = None) -> dict:
    """Run fp32 and int8 evals over the same examples; return the combined report."""
    fp32_backend = HFBackend(settings, model_path=model_path, quantized=False)
    fp32_report = run_eval(fp32_backend, examples, settings, f"{tag}-fp32")

    int8_backend = HFBackend(settings, model_path=model_path, quantized=True)
    int8_report = run_eval(int8_backend, examples, settings, f"{tag}-int8")

    fp32_bytes = dir_size_bytes(model_path)
    int8_bytes = fp32_bytes
    if quant_out is not None:
        save_quantized(int8_backend._model, quant_out)
        int8_bytes = dir_size_bytes(quant_out)

    fp32_acc = fp32_report["metrics"]["classification"]["accuracy"]
    int8_acc = int8_report["metrics"]["classification"]["accuracy"]
    report = {
        "tag": tag,
        "kind": "quant-benchmark",
        "model": str(model_path),
        "config": settings.to_report_dict(),
        "eval": fp32_report["eval"],
        "runs": {"fp32": fp32_report, "int8": int8_report},
        "deltas": {
            "quality": quality_delta(fp32_acc, int8_acc),
            "latency_and_throughput": _latency_delta(fp32_report["metrics"], int8_report["metrics"]),
            "size_bytes": {"fp32_model_dir": fp32_bytes, "int8_state_dict": int8_bytes},
        },
    }
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="sovereign-ai quantization benchmark")
    parser.add_argument("--model-path", required=True, help="local HF model dir")
    parser.add_argument("--tag", default="quant-int8")
    parser.add_argument("--eval-size", type=int, default=0, help="cap eval set (0 = all)")
    parser.add_argument("--synthetic", type=int, default=0, help="N synthetic examples (offline smoke)")
    parser.add_argument("--save-quantized", default=None, help="dir to save the int8 state_dict")
    args = parser.parse_args(argv)

    settings = load_settings()
    try:
        if args.synthetic:
            examples = synthetic_examples(args.synthetic, seed=settings.seed)
        else:
            _, _, eval_examples = load_data(settings)
            examples = eval_examples[: args.eval_size] if args.eval_size else eval_examples
        report = run_benchmark(
            settings, args.model_path, examples, args.tag,
            quant_out=Path(args.save_quantized) if args.save_quantized else None,
        )
        path = write_report(settings, report)
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    d = report["deltas"]
    print(f"tag={report['tag']} n={report['eval']['n']}")
    print(f"fp32 acc={d['quality']['baseline_accuracy']}  int8 acc={d['quality']['candidate_accuracy']}  "
          f"delta={d['quality']['absolute_delta']}")
    lat = d["latency_and_throughput"]
    print(f"p95 {lat['p95_ms']['fp32']}ms -> {lat['p95_ms']['int8']}ms ({lat['p95_ms']['speedup']}x)  "
          f"p99 {lat['p99_ms']['fp32']}ms -> {lat['p99_ms']['int8']}ms ({lat['p99_ms']['speedup']}x)")
    print(f"tok/s {lat['tokens_per_second']['fp32']} -> {lat['tokens_per_second']['int8']} "
          f"({lat['tokens_per_second']['speedup']}x)")
    print(f"report: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
