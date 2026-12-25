"""PubMedQA dataset handling: deterministic subsetting, local cache, offline mode.

The real dataset is fetched once from HuggingFace (free, public) and cached as
JSONL under ``data/``. In offline mode (``SOVEREIGN_OFFLINE=1``) only the cache
is used; a missing cache fails closed with a clear error. Tests use
:func:`synthetic_examples`, which needs no network at all.
"""

from __future__ import annotations

import hashlib
import json
import random
import time
from dataclasses import dataclass
from pathlib import Path

from .config import ConfigError, Settings

LABELS = ("yes", "no", "maybe")
UNKNOWN = "unknown"

_QUESTION_TEMPLATES = (
    "Does {topic} increase the risk of {outcome}?",
    "Is {treatment} effective for {condition}?",
    "Can {biomarker} predict {outcome} in {population} patients?",
    "Does {intervention} improve survival in {condition}?",
    "Is {drug} safe during {context_word}?",
)
_TOPICS = ("statins", "metformin", "aspirin", "vitamin D", "omega-3", "HRT", "screening", "exercise")
_OUTCOMES = ("mortality", "stroke", "diabetes", "fractures", "infection", "remission")
_TREATMENTS = ("metformin", "placebo", "statins", "physiotherapy", "cognitive training")
_CONDITIONS = ("type 2 diabetes", "hypertension", "depression", "COPD", "heart failure")
_BIOMARKERS = ("CRP", "HbA1c", "troponin", "BNP", "IL-6")
_POPULATIONS = ("elderly", "pediatric", "pregnant", "diabetic", "post-surgical")
_DRUGS = ("warfarin", "ibuprofen", "lisinopril", "omeprazole")
_CONTEXT_WORDS = ("pregnancy", "surgery", "renal failure", "liver disease")


@dataclass(frozen=True)
class Example:
    pubid: str
    question: str
    context: str
    long_answer: str
    label: str

    def __post_init__(self) -> None:
        if self.label not in LABELS:
            raise ConfigError(f"label must be one of {LABELS}, got {self.label!r}")

    def to_dict(self) -> dict:
        return {
            "pubid": self.pubid,
            "question": self.question,
            "context": self.context,
            "long_answer": self.long_answer,
            "label": self.label,
        }

    @classmethod
    def from_dict(cls, raw: dict) -> "Example":
        return cls(
            pubid=str(raw["pubid"]),
            question=str(raw["question"]),
            context=str(raw.get("context", "")),
            long_answer=str(raw.get("long_answer", "")),
            label=str(raw["label"]).strip().lower(),
        )


def build_prompt(example: Example, max_context_chars: int | None = None) -> str:
    """The exact prompt the model sees — kept in one place so evals are honest.

    ``max_context_chars`` truncates very long abstracts (with a marker) so
    train and eval see identical prompts; pass the same value everywhere.
    """
    context = example.context or "(no context provided)"
    if max_context_chars is not None and len(context) > max_context_chars:
        context = context[:max_context_chars] + " [...]"
    return (
        "You are a biomedical question-answering assistant. Use the context to "
        "answer the question. Answer with exactly one word: yes, no, or maybe.\n\n"
        f"Context: {context}\n\n"
        f"Question: {example.question}\n\n"
        "Answer:"
    )


def parse_answer(text: str) -> str:
    """Normalize a raw completion to a label; anything unrecognized is UNKNOWN
    (counted as an error by the metrics, never silently mapped to a label)."""
    first = text.strip().split()[0].strip(".,;:!?").lower() if text.strip() else ""
    return first if first in LABELS else UNKNOWN


def synthetic_examples(n: int, seed: int = 42) -> list[Example]:
    """Deterministic, network-free examples for tests and smoke runs."""
    rng = random.Random(seed)
    examples: list[Example] = []
    for i in range(n):
        template = _QUESTION_TEMPLATES[i % len(_QUESTION_TEMPLATES)]
        question = template.format(
            topic=rng.choice(_TOPICS),
            outcome=rng.choice(_OUTCOMES),
            treatment=rng.choice(_TREATMENTS),
            condition=rng.choice(_CONDITIONS),
            biomarker=rng.choice(_BIOMARKERS),
            population=rng.choice(_POPULATIONS),
            intervention=rng.choice(_TREATMENTS),
            drug=rng.choice(_DRUGS),
            context_word=rng.choice(_CONTEXT_WORDS),
        )
        label = LABELS[i % len(LABELS)] if rng.random() < 0.7 else rng.choice(LABELS)
        examples.append(
            Example(
                pubid=f"synthetic-{seed}-{i}",
                question=question,
                context=f"Study {i} examined {question.lower()} with {100 + i} participants.",
                long_answer=f"Synthetic long answer for example {i}.",
                label=label,
            )
        )
    return examples


def split_subset(
    examples: list[Example], train_size: int, val_size: int, seed: int
) -> tuple[list[Example], list[Example]]:
    """Deterministic seeded train/validation split of the artificial pool."""
    if train_size + val_size > len(examples):
        raise ConfigError(
            f"requested train+val ({train_size + val_size}) exceeds pool ({len(examples)})"
        )
    shuffled = list(examples)
    random.Random(seed).shuffle(shuffled)
    return shuffled[:train_size], shuffled[train_size : train_size + val_size]


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    tmp.replace(path)


def _read_jsonl(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def save_cache(settings: Settings, subset: list[Example], eval_examples: list[Example]) -> Path:
    rows = [{"kind": "subset", **ex.to_dict()} for ex in subset] + [
        {"kind": "eval", **ex.to_dict()} for ex in eval_examples
    ]
    _write_jsonl(settings.dataset_cache, rows)
    return settings.dataset_cache


def load_cache(settings: Settings) -> tuple[list[Example], list[Example]]:
    if not settings.dataset_cache.exists():
        raise ConfigError(
            f"offline mode and no dataset cache at {settings.dataset_cache}; "
            "run once with network to build it (or unset SOVEREIGN_OFFLINE)"
        )
    subset: list[Example] = []
    eval_examples: list[Example] = []
    for row in _read_jsonl(settings.dataset_cache):
        example = Example.from_dict(row)
        (eval_examples if row.get("kind") == "eval" else subset).append(example)
    return subset, eval_examples


def _row_to_example(row: dict, fallback_prefix: str, index: int) -> Example:
    context = " ".join(row.get("context", {}).get("contexts", []))
    return Example(
        pubid=str(row.get("pubid", f"{fallback_prefix}-{index}")),
        question=str(row.get("question", "")),
        context=context,
        long_answer=str(row.get("long_answer", "")),
        label=str(row.get("final_decision", "maybe")).strip().lower(),
    )


def _load_split(dataset_id: str, config: str):
    try:
        from datasets import load_dataset  # lazy: heavy import, offline-safe
    except ImportError as exc:
        raise ConfigError(
            "the 'datasets' package is required to download PubMedQA; "
            "install requirements or run with SOVEREIGN_OFFLINE=1 and a cache"
        ) from exc
    return load_dataset(dataset_id, config, split="train", streaming=True)


def fetch_pubmedqa(settings: Settings) -> tuple[list[Example], list[Example]]:
    """Download the PubMedQA pools from HuggingFace (free) and subsample.

    Returns (subset_pool, eval_examples). Two-pass streaming keeps memory
    low: pass 1 collects only pubids from pqa_artificial, selects
    ``subset_size`` of them with a seeded shuffle; pass 2 re-streams (HF
    shard cache makes it cheap) and keeps just the selected rows. The
    expert-labeled split (pqa_labeled) is the eval set and is never trained
    on. Everything is cached to JSONL afterwards.
    """
    if settings.offline:
        return load_cache(settings)
    started = time.monotonic()

    pubids = [
        str(row.get("pubid", f"art-{i}"))
        for i, row in enumerate(_load_split(settings.dataset_id, "pqa_artificial"))
    ]
    order = list(range(len(pubids)))
    random.Random(settings.seed).shuffle(order)
    # Select extra indices so duplicate pubids cannot shrink the subset below
    # the requested size; truncated to exactly subset_size after collection.
    extra = max(1000, settings.subset_size // 10)
    selected = {pubids[i] for i in order[: settings.subset_size + extra]}

    subset: list[Example] = []
    seen: set[str] = set()
    for row in _load_split(settings.dataset_id, "pqa_artificial"):
        pubid = str(row.get("pubid", ""))
        if pubid in selected and pubid not in seen:
            seen.add(pubid)
            subset.append(_row_to_example(row, "art", len(subset)))
            if len(subset) >= settings.subset_size:
                break
    if len(subset) < settings.subset_size:
        raise ConfigError(
            f"pool has {len(pubids)} rows, could only collect {len(subset)} unique "
            f"examples; requested subset {settings.subset_size}"
        )

    eval_examples: list[Example] = []
    for row in _load_split(settings.dataset_id, "pqa_labeled"):
        eval_examples.append(_row_to_example(row, "lbl", len(eval_examples)))
        if len(eval_examples) >= settings.eval_size:
            break

    save_cache(settings, subset, eval_examples)
    print(
        f"fetched {len(pubids)} artificial rows + {len(eval_examples)} labeled "
        f"in {time.monotonic() - started:.1f}s; cached subset={len(subset)} "
        f"eval={len(eval_examples)}"
    )
    return subset, eval_examples


def load_data(settings: Settings) -> tuple[list[Example], list[Example], list[Example]]:
    """Return (train, val, eval). Uses the cache when present unless refresh is set."""
    if settings.dataset_cache.exists() and not settings.dataset_refresh:
        subset, eval_examples = load_cache(settings)
    else:
        subset, eval_examples = fetch_pubmedqa(settings)
    train, val = split_subset(subset, settings.train_size, settings.val_size, settings.seed)
    eval_examples = eval_examples[: settings.eval_size]
    return train, val, eval_examples


def dataset_digest(examples: list[Example]) -> str:
    """Stable fingerprint of an example list (for report reproducibility)."""
    hasher = hashlib.sha256()
    for ex in examples:
        hasher.update(ex.pubid.encode("utf-8"))
        hasher.update(ex.label.encode("utf-8"))
    return hasher.hexdigest()[:16]
