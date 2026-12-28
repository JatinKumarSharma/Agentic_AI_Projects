"""Money parsing to integer paise (plan 05 §7.1: never floats)."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

_CURRENCY_NOISE_RE = re.compile(r"(?i)(?:rs\.?|inr|rupees?)")
_STRIP_RE = re.compile(r"[₹,\s]")


class MoneyParseError(ValueError):
    pass


def parse_money_paise(raw: int | float | str | Decimal | None) -> int:
    """Parse a rupee amount into integer paise.

    Rejects values with non-zero digits beyond 2 decimals; None counts as 0
    (missing optional field).
    """
    if raw is None:
        return 0
    if isinstance(raw, int):
        return raw * 100
    if isinstance(raw, float):
        raw = Decimal(str(raw))
    if isinstance(raw, Decimal):
        value = raw
    else:
        text = _CURRENCY_NOISE_RE.sub("", str(raw))
        text = _STRIP_RE.sub("", text)
        if not text or text in {"-", "."}:
            return 0
        try:
            value = Decimal(text)
        except InvalidOperation as exc:
            raise MoneyParseError(f"unparseable amount: {raw!r}") from exc
    if value != value.quantize(Decimal("0.01")):
        raise MoneyParseError(f"more than 2 decimal places: {raw!r}")
    return int(value * 100)
