"""Versioned legal/business parameters loaded from YAML (plan 05 §5)."""

from pathlib import Path

import yaml


def load_rules(path: Path) -> dict[str, object]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"rules file must contain a mapping: {path}")
    return data
