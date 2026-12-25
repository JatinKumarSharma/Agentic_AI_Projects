"""Evaluation metrics — pure functions, no I/O.

Everything the writeup reports is computed here: classification quality
(accuracy + per-class precision/recall/F1 over yes/no/maybe), latency
percentiles, throughput, and quality deltas between runs.
"""

from __future__ import annotations

from .dataset import LABELS, UNKNOWN


def classification_metrics(y_true: list[str], y_pred: list[str]) -> dict:
    if len(y_true) != len(y_pred):
        raise ValueError("y_true and y_pred must have equal length")
    if not y_true:
        raise ValueError("cannot compute metrics on an empty eval set")

    n = len(y_true)
    correct = sum(1 for t, p in zip(y_true, y_pred) if t == p)
    per_class: dict[str, dict] = {}
    for label in LABELS:
        tp = sum(1 for t, p in zip(y_true, y_pred) if t == label and p == label)
        fp = sum(1 for t, p in zip(y_true, y_pred) if t != label and p == label)
        fn = sum(1 for t, p in zip(y_true, y_pred) if t == label and p != label)
        precision = tp / (tp + fp) if (tp + fp) else 0.0
        recall = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = (
            2 * precision * recall / (precision + recall)
            if (precision + recall)
            else 0.0
        )
        per_class[label] = {
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
            "support": tp + fn,
        }
    macro_f1 = sum(c["f1"] for c in per_class.values()) / len(LABELS)
    unknown_preds = sum(1 for p in y_pred if p == UNKNOWN)
    confusion: dict[str, dict[str, int]] = {}
    for t in LABELS + (UNKNOWN,):
        confusion[t] = {}
        for p in LABELS + (UNKNOWN,):
            confusion[t][p] = sum(
                1 for yt, yp in zip(y_true, y_pred) if yt == t and yp == p
            )
    return {
        "n": n,
        "accuracy": round(correct / n, 4),
        "macro_f1": round(macro_f1, 4),
        "per_class": per_class,
        "unknown_predictions": unknown_preds,
        "confusion": confusion,
    }


def _percentile(sorted_values: list[float], q: float) -> float:
    """Linear-interpolation percentile (same method as numpy's default)."""
    if not sorted_values:
        raise ValueError("no values")
    if len(sorted_values) == 1:
        return sorted_values[0]
    pos = (len(sorted_values) - 1) * q
    low = int(pos)
    high = min(low + 1, len(sorted_values) - 1)
    frac = pos - low
    return sorted_values[low] + (sorted_values[high] - sorted_values[low]) * frac


def latency_stats(times_ms: list[float]) -> dict:
    """Latency percentiles in milliseconds over per-request latencies."""
    if not times_ms:
        raise ValueError("no latency samples")
    ordered = sorted(times_ms)
    mean = sum(ordered) / len(ordered)
    return {
        "count": len(ordered),
        "mean_ms": round(mean, 3),
        "p50_ms": round(_percentile(ordered, 0.50), 3),
        "p95_ms": round(_percentile(ordered, 0.95), 3),
        "p99_ms": round(_percentile(ordered, 0.99), 3),
        "min_ms": round(ordered[0], 3),
        "max_ms": round(ordered[-1], 3),
    }


def throughput_stats(total_completion_tokens: int, total_seconds: float) -> dict:
    if total_seconds <= 0:
        raise ValueError("total_seconds must be positive")
    return {
        "completion_tokens": total_completion_tokens,
        "total_seconds": round(total_seconds, 3),
        "tokens_per_second": round(total_completion_tokens / total_seconds, 3),
    }


def quality_delta(baseline_accuracy: float, candidate_accuracy: float) -> dict:
    """Absolute and relative change in accuracy vs a baseline run."""
    absolute = candidate_accuracy - baseline_accuracy
    relative = (absolute / baseline_accuracy) if baseline_accuracy else 0.0
    return {
        "baseline_accuracy": baseline_accuracy,
        "candidate_accuracy": candidate_accuracy,
        "absolute_delta": round(absolute, 4),
        "relative_delta": round(relative, 4),
    }
