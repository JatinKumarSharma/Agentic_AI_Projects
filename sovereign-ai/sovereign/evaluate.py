"""Eval harness: run a backend over the eval set and write a JSON report.

Usage:
    python -m sovereign.evaluate --backend dummy --synthetic 200 --tag smoke
    python -m sovereign.evaluate --backend hf --eval-size 1000 --tag baseline
    SOVEREIGN_OFFLINE=1 python -m sovereign.evaluate --backend hf --tag offline

Reports land in ``eval-runs/<timestamp>_<tag>.json`` and are meant to be
committed as portfolio evidence.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from .backends import make_backend
from .config import ConfigError, Settings, load_settings
from .dataset import (
    build_prompt,
    dataset_digest,
    load_data,
    parse_answer,
    synthetic_examples,
)
from .metrics import classification_metrics, latency_stats, throughput_stats


def _git_commit(project_root: Path) -> str:
    try:
        out = subprocess.run(
            ["git", "-C", str(project_root), "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=10,
        )
        return out.stdout.strip() if out.returncode == 0 else "unknown"
    except Exception:
        return "unknown"


def run_eval(
    backend,
    examples,
    settings: Settings,
    tag: str,
) -> dict:
    """Run ``backend`` over ``examples`` and build the report dict."""
    if not examples:
        raise ConfigError("eval set is empty")
    predictions = []
    latencies: list[float] = []
    total_tokens = 0
    wall_start = datetime.now(timezone.utc)
    import time as _time

    t0 = _time.perf_counter()
    for ex in examples:
        gen = backend.answer(build_prompt(ex, settings.max_context_chars), settings.max_new_tokens)
        pred = parse_answer(gen.text)
        predictions.append(
            {
                "pubid": ex.pubid,
                "label": ex.label,
                "prediction": pred,
                "raw": gen.text,
                "completion_tokens": gen.completion_tokens,
                "latency_ms": round(gen.latency_ms, 3),
            }
        )
        latencies.append(gen.latency_ms)
        total_tokens += gen.completion_tokens
    total_seconds = _time.perf_counter() - t0

    report = {
        "tag": tag,
        "backend": backend.name,
        "created_at": wall_start.isoformat(timespec="seconds"),
        "git_commit": _git_commit(settings.project_root),
        "config": settings.to_report_dict(),
        "eval": {
            "n": len(examples),
            "digest": dataset_digest(examples),
        },
        "metrics": {
            "classification": classification_metrics(
                [p["label"] for p in predictions], [p["prediction"] for p in predictions]
            ),
            "latency": latency_stats(latencies),
            "throughput": throughput_stats(total_tokens, total_seconds),
        },
        "predictions": predictions,
    }
    return report


def write_report(settings: Settings, report: dict) -> Path:
    settings.ensure_dirs()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    safe_tag = "".join(c if c.isalnum() or c in "-_" else "_" for c in report["tag"]) or "run"
    path = settings.output_dir / f"{stamp}_{safe_tag}.json"
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="sovereign-ai eval harness")
    parser.add_argument("--backend", choices=["dummy", "hf", "ollama"], default="dummy")
    parser.add_argument("--model-path", default=None, help="local model dir (hf backend)")
    parser.add_argument("--adapter-path", default=None, help="LoRA adapter dir (hf backend)")
    parser.add_argument("--model-name", default=None, help="model name (ollama backend)")
    parser.add_argument("--tag", default="run")
    parser.add_argument("--eval-size", type=int, default=0, help="cap eval set size (0 = all)")
    parser.add_argument("--synthetic", type=int, default=0,
                        help="use N synthetic examples instead of the dataset (offline smoke)")
    args = parser.parse_args(argv)

    settings = load_settings()
    try:
        if args.synthetic:
            examples = synthetic_examples(args.synthetic, seed=settings.seed)
        else:
            _, _, eval_examples = load_data(settings)
            examples = eval_examples[: args.eval_size] if args.eval_size else eval_examples
        backend = make_backend(settings, args.backend, model_path=args.model_path,
                               adapter_path=args.adapter_path, model_name=args.model_name)
        report = run_eval(backend, examples, settings, args.tag)
        path = write_report(settings, report)
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    cls = report["metrics"]["classification"]
    lat = report["metrics"]["latency"]
    thr = report["metrics"]["throughput"]
    print(f"tag={report['tag']} backend={report['backend']} n={report['eval']['n']}")
    print(f"accuracy={cls['accuracy']} macro_f1={cls['macro_f1']} unknown={cls['unknown_predictions']}")
    print(f"latency mean={lat['mean_ms']}ms p95={lat['p95_ms']}ms p99={lat['p99_ms']}ms")
    print(f"throughput={thr['tokens_per_second']} tok/s")
    print(f"report: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
