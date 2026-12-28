"""Versioned legal/business parameters loaded from YAML (plan 05 §5)."""

from pathlib import Path

import yaml


def load_rules(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))
