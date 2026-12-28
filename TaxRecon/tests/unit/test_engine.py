"""Tests for the P0 deterministic engine: gstin, money, normalise, matching."""

from __future__ import annotations

import pytest

from taxrecon.engine import matching
from taxrecon.engine.gstin import GSTIN_RE, check_digit, is_valid, state_code
from taxrecon.engine.money import MoneyParseError, parse_money_paise
from taxrecon.engine.normalise import (
    InvoiceLine,
    build_line,
    invoice_key_from_norm,
    key_variants,
    mark_duplicates,
    normalise_invoice_no,
    pair_amendments,
)

G1 = "27AAAPZ1234C1ZV"
G2 = "29BBBQU5678D1Z" + check_digit("29BBBQU5678D1Z")


def _mk_reg(
    lid: str, no: str, date: str, total: int, gstin: str = G1, doc_type: str = "invoice"
) -> InvoiceLine:
    return build_line(
        side="register",
        line_id=lid,
        gstin=gstin,
        invoice_no=no,
        invoice_date=date,
        taxable_paise=total,
        total_paise=total,
        doc_type=doc_type,
    )


def _mk_2b(
    lid: str, no: str, date: str, total: int, gstin: str = G1, doc_type: str = "invoice"
) -> InvoiceLine:
    return build_line(
        side="gstr2b",
        line_id=lid,
        gstin=gstin,
        invoice_no=no,
        invoice_date=date,
        taxable_paise=total,
        total_paise=total,
        doc_type=doc_type,
    )


# --- GSTIN ------------------------------------------------------------------


def test_gstin_regex_and_state() -> None:
    assert GSTIN_RE.match(G1)
    assert state_code(G1) == "27"
    assert not GSTIN_RE.match("hello")


def test_check_digit_algorithm_is_self_consistent() -> None:
    first14 = G1[:14]
    g = first14 + check_digit(first14)
    assert is_valid(g)
    bad = g[:14] + ("A" if g[14] != "A" else "B")
    assert not is_valid(bad)
    assert not is_valid("99AAAPZ1234C1ZV")  # state 99 not in the table


# --- money ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "paise"),
    [
        (1234, 123400),
        ("₹1,234.50", 123450),
        ("Rs 12,345", 1234500),
        ("INR 0.99", 99),
        ("", 0),
        (None, 0),
        ("-", 0),
        (0.1, 10),
    ],
)
def test_parse_money_paise(raw: object, paise: int) -> None:
    assert parse_money_paise(raw) == paise  # type: ignore[arg-type]


def test_parse_money_rejects_three_decimals() -> None:
    with pytest.raises(MoneyParseError):
        parse_money_paise("10.123")


# --- invoice normalisation --------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "norm"),
    [
        ("INV-001/A", "INV001A"),
        ("  inv  001 ", "INV001"),
        ("ＩＮＶ－１", "INV1"),
        ("inv#₹001", "INV001"),
    ],
)
def test_normalise_invoice_no(raw: str, norm: str) -> None:
    assert normalise_invoice_no(raw) == norm


def test_invoice_key_spec_examples() -> None:
    # plan 05 §7.1: INV/0027/26-27 -> 27 ; INV-27 -> 27 ; INV/0101/26-27 -> 101
    key_a = invoice_key_from_norm(normalise_invoice_no("INV/0027/26-27"))
    key_b = invoice_key_from_norm(normalise_invoice_no("INV-27"))
    assert key_a == "27"
    assert key_a == key_b
    assert invoice_key_from_norm(normalise_invoice_no("INV/0101/26-27")) == "101"


def test_invoice_key_edge_cases() -> None:
    assert invoice_key_from_norm("12345") == "12345"
    assert invoice_key_from_norm("2627") == "2627"  # only FY digits: keep the number
    assert invoice_key_from_norm("INV0027FY2627") == "27"


def test_key_variants_drop_leading_and_trailing_alpha() -> None:
    variants = key_variants(invoice_key_from_norm("X/INV-27/A"))
    assert variants[0] == "X-27-A"
    assert "27-A" in variants
    assert "X-27" in variants
    assert "27" in variants
    assert len(set(variants)) == len(variants)


# --- matching tiers ---------------------------------------------------------


def test_t0_exact_match() -> None:
    res = matching.match(
        [_mk_reg("r1", "INV-1", "2026-04-05", 118000)],
        [_mk_2b("b1", "INV-1", "2026-04-05", 118000)],
    )
    assert res.outcomes["r1"].bucket == "matched"
    assert res.outcomes["r1"].tier == 0
    assert res.outcomes["r1"].counterpart_line_id == "b1"
    assert res.outcomes["b1"].counterpart_line_id == "r1"


def test_t1_variant_match_same_amount_and_gstin() -> None:
    reg = [_mk_reg("r1", "X/INV-1", "2026-04-05", 118000)]
    two = [_mk_2b("b1", "INV-1", "2026-04-05", 118000)]
    res = matching.match(reg, two)
    assert res.outcomes["r1"].bucket == "matched"
    assert res.outcomes["r1"].tier == 1


def test_t1_requires_amount_within_tolerance() -> None:
    reg = [_mk_reg("r1", "X/INV-1", "2026-04-05", 118000)]
    two = [_mk_2b("b1", "INV-1", "2026-04-05", 500000)]
    res = matching.match(reg, two)
    assert res.outcomes["r1"].bucket == "open"
    assert res.outcomes["b1"].bucket == "missing"


def test_missing_and_open_buckets() -> None:
    res = matching.match(
        [_mk_reg("r1", "INV-1", "2026-04-05", 118000)],
        [_mk_2b("b1", "INV-9", "2026-04-05", 999000)],
    )
    assert res.outcomes["r1"].bucket == "open"
    assert res.outcomes["b1"].bucket == "missing"


def test_ambiguous_when_two_register_lines_claim_one_2b() -> None:
    reg = [
        _mk_reg("r1", "INV-1", "2026-04-05", 118000),
        _mk_reg("r2", "INV-1", "2026-04-05", 118000),
    ]
    res = matching.match(reg, [_mk_2b("b1", "INV-1", "2026-04-05", 118000)])
    assert res.outcomes["r1"].bucket == "ambiguous"
    assert res.outcomes["r2"].bucket == "ambiguous"
    assert res.outcomes["b1"].bucket == "ambiguous"


def test_credit_note_never_matches_invoice() -> None:
    res = matching.match(
        [_mk_reg("r1", "INV-1", "2026-04-05", 118000)],
        [_mk_2b("b1", "INV-1", "2026-04-05", 118000, doc_type="credit_note")],
    )
    assert res.outcomes["r1"].bucket == "open"
    assert res.outcomes["b1"].bucket == "missing"


def test_rcm_register_lines_excluded() -> None:
    reg = build_line(
        side="register",
        line_id="r1",
        gstin=G1,
        invoice_no="INV-1",
        invoice_date="2026-04-05",
        taxable_paise=118000,
        total_paise=118000,
        is_rcm=True,
    )
    res = matching.match([reg], [_mk_2b("b1", "INV-1", "2026-04-05", 118000)])
    assert res.outcomes["r1"].bucket == "rcm"
    assert res.outcomes["b1"].bucket == "missing"


def test_different_supplier_same_invoice_does_not_match() -> None:
    res = matching.match(
        [_mk_reg("r1", "INV-1", "2026-04-05", 118000, gstin=G1)],
        [_mk_2b("b1", "INV-1", "2026-04-05", 118000, gstin=G2)],
    )
    assert res.outcomes["r1"].bucket == "open"
    assert res.outcomes["b1"].bucket == "missing"


def test_duplicate_flag_marks_second_line() -> None:
    lines = [
        _mk_reg("a1", "INV-1", "2026-04-05", 100000),
        _mk_reg("a2", "inv 1", "2026-04-06", 100050),
    ]
    mark_duplicates(lines)
    assert not lines[0].is_duplicate
    assert lines[1].is_duplicate


# --- P1-05 normalisation and validation -------------------------------------


def test_bad_gstin_check_digit_is_flagged_not_dropped() -> None:
    bad = build_line(
        side="register",
        line_id="bad",
        gstin="27AAAPZ1234C1ZV",  # correct format/state, wrong check digit
        invoice_no="INV-9",
        invoice_date="2026-04-05",
        taxable_paise=100000,
        total_paise=100000,
    )
    good = build_line(
        side="register",
        line_id="good",
        gstin=G2,
        invoice_no="INV-10",
        invoice_date="2026-04-05",
        taxable_paise=100000,
        total_paise=100000,
    )
    assert bad.gstin_valid is False
    assert good.gstin_valid is True
    assert bad.invoice_key and bad.state == "27"  # row survives normalisation


def test_doc_type_from_invoice_number_prefix() -> None:
    assert _mk_reg("c1", "CN/77", "2026-11-12", 23600).doc_type == "credit_note"
    assert _mk_reg("c2", "CR-12", "2026-11-12", 23600).doc_type == "credit_note"
    assert _mk_reg("d1", "DN 7", "2026-11-12", 23600).doc_type == "debit_note"
    assert _mk_reg("i1", "CRESENT-5", "2026-11-12", 23600).doc_type == "invoice"
    assert (
        _mk_reg("a1", "AM/001", "2026-11-12", 23600, doc_type="amendment").doc_type == "amendment"
    )


def test_credit_note_pairs_with_credit_note_not_debit_note() -> None:
    reg = [
        _mk_reg("r1", "CN/77", "2026-11-12", 23600, doc_type="credit_note"),
        _mk_reg("r2", "DN/78", "2026-11-12", 23600, doc_type="debit_note"),
    ]
    two_b = [
        _mk_2b("b1", "CN 77", "2026-11-12", 23600, doc_type="credit_note"),
        _mk_2b("b2", "DN 78", "2026-11-12", 23600, doc_type="debit_note"),
    ]
    res = matching.match(reg, two_b)
    assert res.outcomes["r1"].counterpart_line_id == "b1"
    assert res.outcomes["r2"].counterpart_line_id == "b2"
    assert res.outcomes["r1"].bucket == "matched"
    assert res.outcomes["r2"].bucket == "matched"


def test_rcm_line_is_excluded_from_matching() -> None:
    reg = [
        build_line(
            side="register",
            line_id="r1",
            gstin=G1,
            invoice_no="INV-1",
            invoice_date="2026-04-05",
            taxable_paise=100000,
            total_paise=100000,
            is_rcm=True,
        )
    ]
    two_b = [_mk_2b("b1", "INV-1", "2026-04-05", 100000)]
    res = matching.match(reg, two_b)
    assert res.outcomes["r1"].bucket == "rcm"
    assert res.outcomes["r1"].counterpart_line_id is None
    assert res.outcomes["b1"].bucket == "missing"


def test_duplicate_tolerance_is_one_rupee() -> None:
    within = [
        _mk_reg("a1", "INV-1", "2026-04-05", 100000),
        _mk_reg("a2", "INV-1", "2026-04-05", 100100),  # +100 paise = Rs 1 -> duplicate
    ]
    mark_duplicates(within)
    assert within[1].is_duplicate is True

    outside = [
        _mk_reg("b1", "INV-2", "2026-04-05", 100000),
        _mk_reg("b2", "INV-2", "2026-04-05", 100101),  # +101 paise -> not a duplicate
    ]
    mark_duplicates(outside)
    assert outside[1].is_duplicate is False


def test_duplicates_compare_against_existing_lines() -> None:
    existing = [("register", G1, _mk_reg("e0", "INV-3", "2026-04-05", 50000).invoice_key, 50000)]
    fresh = [_mk_reg("n1", "INV-3", "2026-04-05", 50050)]
    mark_duplicates(fresh, existing)
    assert fresh[0].is_duplicate is True


def test_amendment_pairs_with_its_original() -> None:
    original = _mk_reg("o1", "INV/10", "2026-04-05", 100000)
    amendment = build_line(
        side="register",
        line_id="a1",
        gstin=G1,
        invoice_no="AM/001",
        invoice_date="2026-04-20",
        taxable_paise=120000,
        total_paise=120000,
        doc_type="amendment",
        amendment_of="INV/10",
    )
    other_supplier = build_line(
        side="register",
        line_id="a2",
        gstin=G2,
        invoice_no="AM/002",
        invoice_date="2026-04-20",
        taxable_paise=120000,
        total_paise=120000,
        doc_type="amendment",
        amendment_of="INV/10",
    )
    pairs = pair_amendments([original, amendment, other_supplier])
    assert pairs == {"a1": "o1"}
