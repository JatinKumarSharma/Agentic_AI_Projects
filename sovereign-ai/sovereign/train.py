"""LoRA fine-tuning slice.

Trains a LoRA adapter on the PubMedQA train split with prompt-masked loss
(only the yes/no/maybe answer tokens contribute). CPU-safe: fp32, batch 1,
gradient accumulation, short sequence window.

Usage:
    python -m sovereign.train --model-path models/Qwen3-0.6B --tag lora-r8 \
        --train-limit 2000 --epochs 1 --out models/lora-r8
    # then evaluate the adapter:
    python -m sovereign.evaluate --backend hf --model-path models/Qwen3-0.6B \
        --adapter-path models/lora-r8/adapter --tag lora-r8-eval
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

from .config import ConfigError, Settings, load_settings
from .dataset import build_prompt, load_data, synthetic_examples

MASK = -100


def make_features(examples, tokenizer, max_seq_len: int, max_context_chars: int | None) -> list[dict]:
    """Tokenize prompt+answer; mask all prompt tokens with -100 so the loss
    only covers the answer. Examples whose prompt alone fills the window are
    skipped (nothing trainable)."""
    features: list[dict] = []
    for ex in examples:
        prompt_ids = tokenizer(build_prompt(ex, max_context_chars), add_special_tokens=False)["input_ids"]
        answer_ids = tokenizer(ex.label, add_special_tokens=False)["input_ids"] + [tokenizer.eos_token_id]
        input_ids = (prompt_ids + answer_ids)[:max_seq_len]
        cut = min(len(prompt_ids), len(input_ids))
        labels = [MASK] * cut + input_ids[cut:]
        if all(label == MASK for label in labels):
            continue
        features.append({"input_ids": input_ids, "labels": labels})
    return features


def make_collator(pad_token_id: int):
    """Pad a batch to its longest sequence; pad labels with MASK."""

    def collate(batch: list[dict]) -> dict:
        import torch

        max_len = max(len(item["input_ids"]) for item in batch)
        input_ids, labels, attention = [], [], []
        for item in batch:
            pad = max_len - len(item["input_ids"])
            input_ids.append(item["input_ids"] + [pad_token_id] * pad)
            labels.append(item["labels"] + [MASK] * pad)
            attention.append([1] * len(item["input_ids"]) + [0] * pad)
        return {
            "input_ids": torch.tensor(input_ids, dtype=torch.long),
            "labels": torch.tensor(labels, dtype=torch.long),
            "attention_mask": torch.tensor(attention, dtype=torch.long),
        }

    return collate


class _ListDataset:
    def __init__(self, features: list[dict]) -> None:
        self.features = features

    def __len__(self) -> int:
        return len(self.features)

    def __getitem__(self, index: int) -> dict:
        return self.features[index]


def train_lora(
    settings: Settings,
    train_examples,
    out_dir: Path,
    model_path: str | Path | None = None,
) -> dict:
    """Fine-tune a LoRA adapter and save it under ``out_dir/adapter``.

    Returns a summary dict (also written to ``out_dir/train-summary.json``).
    """
    try:
        import torch
        from peft import LoraConfig, TaskType, get_peft_model
        from transformers import (
            AutoModelForCausalLM,
            AutoTokenizer,
            Trainer,
            TrainingArguments,
        )
    except ImportError as exc:
        raise ConfigError(f"training requires torch/transformers/peft: {exc}") from exc

    source = str(model_path or settings.model_id)
    out_dir.mkdir(parents=True, exist_ok=True)
    adapter_dir = out_dir / "adapter"

    tokenizer = AutoTokenizer.from_pretrained(source, local_files_only=settings.offline)
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token
    model = AutoModelForCausalLM.from_pretrained(
        source, dtype=torch.float32, local_files_only=settings.offline
    )
    model.config.use_cache = False

    features = make_features(train_examples, tokenizer, settings.max_seq_len, settings.max_context_chars)
    if not features:
        raise ConfigError("no trainable features after tokenization (window too small?)")

    lora = LoraConfig(
        task_type=TaskType.CAUSAL_LM,
        r=settings.lora_r,
        lora_alpha=settings.lora_alpha,
        lora_dropout=0.05,
        target_modules=list(settings.lora_targets),
    )
    model = get_peft_model(model, lora)
    model.print_trainable_parameters()

    # transformers v5: warmup_ratio was removed; use warmup_steps (3% of est. steps)
    est_steps = max(
        1, int(len(features) / settings.batch_size / settings.grad_accum * settings.epochs)
    )
    args = TrainingArguments(
        output_dir=str(out_dir / "checkpoints"),
        per_device_train_batch_size=settings.batch_size,
        gradient_accumulation_steps=settings.grad_accum,
        num_train_epochs=settings.epochs,
        learning_rate=settings.learning_rate,
        lr_scheduler_type="cosine",
        warmup_steps=max(1, int(0.03 * est_steps)),
        max_grad_norm=1.0,
        logging_steps=10,
        save_strategy="steps",          # checkpointing: a killed run can resume
        save_steps=settings.save_steps,
        save_total_limit=2,
        report_to=[],
        use_cpu=True,
        seed=settings.seed,
        dataloader_num_workers=0,
    )
    trainer = Trainer(
        model=model,
        args=args,
        train_dataset=_ListDataset(features),
        data_collator=make_collator(tokenizer.pad_token_id),
        processing_class=tokenizer,
    )

    # Resume from the newest checkpoint if one exists and resuming is enabled;
    # otherwise train from scratch. Nothing is written until the end, so a
    # killed run leaves either a checkpoint (resumable) or nothing (clean).
    ckpt_root = out_dir / "checkpoints"
    has_ckpt = settings.resume and ckpt_root.exists() and any(ckpt_root.glob("checkpoint-*"))
    started = time.perf_counter()
    result = trainer.train(resume_from_checkpoint=True if has_ckpt else None)
    train_seconds = time.perf_counter() - started
    model.save_pretrained(str(adapter_dir))
    tokenizer.save_pretrained(str(adapter_dir))

    losses = [
        entry["loss"] for entry in trainer.state.log_history if isinstance(entry, dict) and "loss" in entry
    ]
    summary = {
        "model": source,
        "adapter_dir": str(adapter_dir),
        "train_examples": len(train_examples),
        "trainable_features": len(features),
        "epochs": settings.epochs,
        "lora_r": settings.lora_r,
        "lora_alpha": settings.lora_alpha,
        "learning_rate": settings.learning_rate,
        "max_seq_len": settings.max_seq_len,
        "batch_size": settings.batch_size,
        "grad_accum": settings.grad_accum,
        "train_seconds": round(train_seconds, 1),
        "resumed_from_checkpoint": bool(has_ckpt),
        "train_loss_final": result.training_loss,
        "loss_curve": [round(l, 5) for l in losses],
        "seed": settings.seed,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    (out_dir / "train-summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="sovereign-ai LoRA fine-tune")
    parser.add_argument("--model-path", default=None, help="local HF model dir or HF id")
    parser.add_argument("--out", default=None, help="output dir (default models/lora-<tag>)")
    parser.add_argument("--tag", default="lora")
    parser.add_argument("--train-limit", type=int, default=0, help="cap train examples (0 = all)")
    parser.add_argument("--epochs", type=float, default=0.0, help="override epochs (0 = use settings)")
    parser.add_argument("--synthetic", type=int, default=0, help="train on N synthetic examples (offline)")
    args = parser.parse_args(argv)

    settings = load_settings()
    limit = args.train_limit or settings.train_limit
    if args.epochs > 0:
        settings = replace(settings, epochs=args.epochs)
    try:
        if args.synthetic:
            train_examples = synthetic_examples(args.synthetic, seed=settings.seed)
        else:
            train_examples, _, _ = load_data(settings)
            train_examples = train_examples[:limit]
        out_dir = Path(args.out) if args.out else settings.model_dir / f"lora-{args.tag}"
        summary = train_lora(settings, train_examples, out_dir, model_path=args.model_path)
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    print(f"trained on {summary['train_examples']} examples "
          f"({summary['trainable_features']} features) in {summary['train_seconds']}s")
    print(f"final loss {summary['train_loss_final']}")
    print(f"adapter: {summary['adapter_dir']}")
    print(f"summary: {Path(summary['adapter_dir']).parent / 'train-summary.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
