"""Environment-driven configuration. No secrets are read anywhere in this
package; ``.env`` files are gitignored and never loaded automatically."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class ConfigError(RuntimeError):
    """Raised for invalid configuration; fails closed."""


def _parse_bool(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_int(value: str, name: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise ConfigError(f"{name} must be an integer, got {value!r}") from exc
    if parsed <= 0:
        raise ConfigError(f"{name} must be positive, got {parsed}")
    return parsed


def _parse_path(value: str, name: str) -> Path:
    path = Path(value).expanduser()
    if not path.is_absolute():
        raise ConfigError(f"{name} must be an absolute path, got {value!r}")
    return path


@dataclass(frozen=True)
class Settings:
    """All knobs of the project. Defaults are local-only and offline-safe."""

    project_root: Path = field(default=PROJECT_ROOT)
    data_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "data")
    model_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "models")
    output_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "eval-runs")
    dataset_id: str = "qiaojin/PubMedQA"
    model_id: str = "Qwen/Qwen3-0.6B"  # HF fallback (ungated, Apache-2.0)
    ollama_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "llama3.2:3b"  # local ollama model used when present
    subset_size: int = 50_000
    train_size: int = 45_000
    val_size: int = 5_000
    eval_size: int = 1_000
    seed: int = 42
    max_new_tokens: int = 8
    max_context_chars: int = 4_000
    # training knobs (LoRA slice)
    train_limit: int = 2_000
    epochs: float = 1.0
    max_seq_len: int = 768
    lora_r: int = 8
    lora_alpha: int = 16
    lora_targets: tuple = ("q_proj", "v_proj")
    learning_rate: float = 2e-4
    batch_size: int = 1
    grad_accum: int = 8
    save_steps: int = 250
    resume: bool = True
    offline: bool = False
    dataset_refresh: bool = False

    def __post_init__(self) -> None:
        if self.train_size + self.val_size != self.subset_size:
            raise ConfigError(
                "train_size + val_size must equal subset_size "
                f"({self.train_size} + {self.val_size} != {self.subset_size})"
            )
        if self.eval_size > self.subset_size:
            raise ConfigError("eval_size cannot exceed subset_size")
        for name in ("max_context_chars", "train_limit", "max_seq_len", "lora_r",
                     "lora_alpha", "batch_size", "grad_accum", "save_steps"):
            if getattr(self, name) <= 0:
                raise ConfigError(f"{name} must be positive")
        if self.epochs <= 0:
            raise ConfigError("epochs must be positive")
        if self.learning_rate <= 0:
            raise ConfigError("learning_rate must be positive")

    def ensure_dirs(self) -> None:
        for directory in (self.data_dir, self.model_dir, self.output_dir):
            directory.mkdir(parents=True, exist_ok=True)

    @property
    def dataset_cache(self) -> Path:
        return self.data_dir / "pubmedqa_cache.jsonl"

    def to_report_dict(self) -> dict:
        return {
            "dataset_id": self.dataset_id,
            "model_id": self.model_id,
            "ollama_url": self.ollama_url,
            "ollama_model": self.ollama_model,
            "subset_size": self.subset_size,
            "train_size": self.train_size,
            "val_size": self.val_size,
            "eval_size": self.eval_size,
            "seed": self.seed,
            "max_new_tokens": self.max_new_tokens,
            "max_context_chars": self.max_context_chars,
            "train_limit": self.train_limit,
            "epochs": self.epochs,
            "lora_r": self.lora_r,
            "lora_alpha": self.lora_alpha,
            "learning_rate": self.learning_rate,
            "offline": self.offline,
        }


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    """Build Settings from environment variables (all optional)."""

    env = os.environ if env is None else env

    def get(name: str, default: str) -> str:
        return env.get(name, default)

    return Settings(
        project_root=PROJECT_ROOT,
        data_dir=_parse_path(get("SOVEREIGN_DATA_DIR", str(PROJECT_ROOT / "data")), "SOVEREIGN_DATA_DIR"),
        model_dir=_parse_path(get("SOVEREIGN_MODEL_DIR", str(PROJECT_ROOT / "models")), "SOVEREIGN_MODEL_DIR"),
        output_dir=_parse_path(get("SOVEREIGN_OUTPUT_DIR", str(PROJECT_ROOT / "eval-runs")), "SOVEREIGN_OUTPUT_DIR"),
        dataset_id=get("SOVEREIGN_DATASET_ID", "qiaojin/PubMedQA"),
        model_id=get("SOVEREIGN_MODEL_ID", "Qwen/Qwen3-0.6B"),
        ollama_url=get("SOVEREIGN_OLLAMA_URL", "http://127.0.0.1:11434"),
        ollama_model=get("SOVEREIGN_OLLAMA_MODEL", "llama3.2:3b"),
        subset_size=_parse_int(get("SOVEREIGN_SUBSET_SIZE", "50000"), "SOVEREIGN_SUBSET_SIZE"),
        train_size=_parse_int(get("SOVEREIGN_TRAIN_SIZE", "45000"), "SOVEREIGN_TRAIN_SIZE"),
        val_size=_parse_int(get("SOVEREIGN_VAL_SIZE", "5000"), "SOVEREIGN_VAL_SIZE"),
        eval_size=_parse_int(get("SOVEREIGN_EVAL_SIZE", "1000"), "SOVEREIGN_EVAL_SIZE"),
        seed=_parse_int(get("SOVEREIGN_SEED", "42"), "SOVEREIGN_SEED"),
        max_new_tokens=_parse_int(get("SOVEREIGN_MAX_NEW_TOKENS", "8"), "SOVEREIGN_MAX_NEW_TOKENS"),
        max_context_chars=_parse_int(get("SOVEREIGN_MAX_CONTEXT_CHARS", "4000"), "SOVEREIGN_MAX_CONTEXT_CHARS"),
        train_limit=_parse_int(get("SOVEREIGN_TRAIN_LIMIT", "2000"), "SOVEREIGN_TRAIN_LIMIT"),
        epochs=float(get("SOVEREIGN_EPOCHS", "1.0")),
        max_seq_len=_parse_int(get("SOVEREIGN_MAX_SEQ_LEN", "768"), "SOVEREIGN_MAX_SEQ_LEN"),
        lora_r=_parse_int(get("SOVEREIGN_LORA_R", "8"), "SOVEREIGN_LORA_R"),
        lora_alpha=_parse_int(get("SOVEREIGN_LORA_ALPHA", "16"), "SOVEREIGN_LORA_ALPHA"),
        lora_targets=tuple(
            t.strip() for t in get("SOVEREIGN_LORA_TARGETS", "q_proj,v_proj").split(",") if t.strip()
        ),
        learning_rate=float(get("SOVEREIGN_LR", "2e-4")),
        batch_size=_parse_int(get("SOVEREIGN_BATCH_SIZE", "1"), "SOVEREIGN_BATCH_SIZE"),
        grad_accum=_parse_int(get("SOVEREIGN_GRAD_ACCUM", "8"), "SOVEREIGN_GRAD_ACCUM"),
        save_steps=_parse_int(get("SOVEREIGN_SAVE_STEPS", "250"), "SOVEREIGN_SAVE_STEPS"),
        resume=_parse_bool(get("SOVEREIGN_RESUME", "1")),
        offline=_parse_bool(get("SOVEREIGN_OFFLINE", "0")),
        dataset_refresh=_parse_bool(get("SOVEREIGN_DATASET_REFRESH", "0")),
    )
