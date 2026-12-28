"""TaxRecon - GST input tax credit reconciliation engine."""

from __future__ import annotations

from pathlib import Path

__version__ = "0.1.0"


def build_revision() -> str | None:
    """Git revision baked into the image at /app/REVISION; None in a source checkout."""
    path = Path(__file__).resolve().parents[2] / "REVISION"
    if not path.is_file():
        return None
    return path.read_text(encoding="utf-8").strip() or None
