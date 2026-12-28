"""Downloadable upload templates for `GET /snapshots/template/{kind}` (plan 05 §6.1, P1-04)."""

from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass

from taxrecon.engine.parsers.register_csv import canonical_fields

# Valid GSTINs (check digit verified) so a template upload clears the GSTIN flag.
SAMPLE_GSTIN = "27AAPFU0939F1ZW"
SAMPLE_DATE = "05-11-2026"

_SAMPLE_REGISTER_ROW = {
    "gstin": SAMPLE_GSTIN,
    "invoice_no": "INV/0027/26-27",
    "invoice_date": SAMPLE_DATE,
    "taxable_value": "10000.00",
    "total": "11800.00",
    "igst": "1800.00",
    "cgst": "0.00",
    "sgst": "0.00",
    "cess": "0.00",
    "doc_type": "invoice",
    "is_rcm": "N",
    "party_name": "Zeta Traders",
    "amendment_of": "",
}


@dataclass(frozen=True)
class TemplateFile:
    kind: str
    content: bytes
    media_type: str
    extension: str

    @property
    def filename(self) -> str:
        return f"taxrecon-{self.kind}-template.{self.extension}"


def _register_template() -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    fields = canonical_fields()
    writer.writerow(fields)
    writer.writerow([_SAMPLE_REGISTER_ROW.get(field, "") for field in fields])
    return buffer.getvalue().encode("utf-8")


def _gstr2b_template() -> bytes:
    doc = {
        "data": {
            "docdata": {
                "b2b": [
                    {
                        "ctin": SAMPLE_GSTIN,
                        "trdnm": "Zeta Traders",
                        "inv": [
                            {
                                "inum": "INV/0027/26-27",
                                "idt": SAMPLE_DATE,
                                "val": 11800,
                                "txval": 10000,
                                "iamt": 1800,
                                "inv_typ": "R",
                                "rchrg": "N",
                            }
                        ],
                    }
                ]
            }
        }
    }
    return (json.dumps(doc, indent=2) + "\n").encode("utf-8")


def snapshot_template(kind: str) -> TemplateFile:
    if kind == "register":
        return TemplateFile(kind, _register_template(), "text/csv; charset=utf-8", "csv")
    if kind == "gstr2b":
        return TemplateFile(kind, _gstr2b_template(), "application/json", "json")
    raise ValueError(f"no template for snapshot kind {kind!r} (available: gstr2b, register)")
