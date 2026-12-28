"""GSTIN format, state-code and check-digit validation (plan 05 §7.1)."""

from __future__ import annotations

import re

GSTIN_RE = re.compile(r"^\d{2}[A-Z]{5}\d{4}[A-Z][A-Z\d]Z[A-Z\d]$")

STATE_CODES: dict[str, str] = {
    "01": "Jammu and Kashmir",
    "02": "Himachal Pradesh",
    "03": "Punjab",
    "04": "Chandigarh",
    "05": "Uttarakhand",
    "06": "Haryana",
    "07": "Delhi",
    "08": "Rajasthan",
    "09": "Uttar Pradesh",
    "10": "Bihar",
    "11": "Sikkim",
    "12": "Arunachal Pradesh",
    "13": "Nagaland",
    "14": "Manipur",
    "15": "Mizoram",
    "16": "Tripura",
    "17": "Meghalaya",
    "18": "Assam",
    "19": "West Bengal",
    "20": "Jharkhand",
    "21": "Odisha",
    "22": "Chhattisgarh",
    "23": "Madhya Pradesh",
    "24": "Gujarat",
    "26": "Dadra and Nagar Haveli and Daman and Diu",
    "27": "Maharashtra",
    "29": "Karnataka",
    "30": "Goa",
    "31": "Lakshadweep",
    "32": "Kerala",
    "33": "Tamil Nadu",
    "34": "Puducherry",
    "35": "Andaman and Nicobar Islands",
    "36": "Telangana",
    "37": "Andhra Pradesh",
    "38": "Ladakh",
}

_BASE36 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def _b36_value(ch: str) -> int:
    return _BASE36.index(ch)


def _b36_char(value: int) -> str:
    return _BASE36[value]


def check_digit(gstin14: str) -> str:
    """Check digit per plan 05 §7.1: weights 1,2 alternating over base-36 values."""
    total = sum(
        _b36_value(ch) * (1 if i % 2 == 0 else 2) for i, ch in enumerate(gstin14[:14].upper())
    )
    return _b36_char((36 - (total % 36)) % 36)


def is_valid_format(gstin: str) -> bool:
    return bool(GSTIN_RE.match(gstin.upper()))


def state_code(gstin: str) -> str | None:
    code = gstin[:2]
    return code if code in STATE_CODES else None


def pan(gstin: str) -> str | None:
    return gstin[2:12].upper() if len(gstin) >= 12 else None


def is_valid(gstin: str) -> bool:
    """Full validation: format, state code in the table, check digit."""
    g = gstin.upper()
    return (
        is_valid_format(g)
        and state_code(g) is not None
        and len(g) == 15
        and check_digit(g[:14]) == g[14]
    )
