"""Demo workspace service: seeded runs, state payload, exception cards (P6b-03).

Everything here is read-only over the demo org's data: `run_demo` executes the
real engine on the seeded snapshots and persists one `ReconRun` per period with
`Match` rows; `demo_state` and `get_exception` turn those rows into the JSON the
`/demo` page renders. The AI diagnosis slot is honest by design: until the agent
layer (P3/P4) exists the diagnosis block reports unavailable and the
deterministic labels carry the demo — no fake model output.
"""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from taxrecon import __version__
from taxrecon.api.errors import ExceptionNotFoundError, TaxReconError
from taxrecon.config import Settings
from taxrecon.demo import dataset
from taxrecon.demo.seed import (
    DEMO_SNAPSHOT_NAMES,
    demo_snapshot_ids,
    reset_demo_org,
)
from taxrecon.engine.matching import BUCKETS, load_thresholds, match
from taxrecon.engine.normalise import InvoiceLine as EngineLine
from taxrecon.engine.normalise import build_line
from taxrecon.models.foundation import InvoiceLine, Match, ReconRun, Snapshot

DIAGNOSIS_ALLOWANCE = "1 request per visitor per day, up to 2 exceptions per request"
DIAGNOSIS_REASON = (
    "AI diagnosis needs the agent layer (plan phases P3/P4), which is not built yet. "
    "Every exception carries its deterministic label and recommended action meanwhile."
)

_BUCKET_LABELS: dict[str, str] = {
    "matched": "Matched",
    "matched_with_diff": "Matched with difference",
    "open": "Open (in books, not on 2B)",
    "missing": "Missing (on 2B, not in books)",
    "ambiguous": "Ambiguous",
    "rcm": "Reverse charge (RCM)",
}

# Buckets an exception card is built for; plain `matched` lines are only shown
# when the dataset gave them a story (T1/T2 variant pairs).
_CARD_BUCKETS = frozenset({"matched_with_diff", "open", "missing", "ambiguous"})

_RULES_VERSION = "match_thresholds-v1"


def _cards_for_line(label_info: dataset.LabelInfo | None, blocked: str | None) -> bool:
    """A `matched` line only earns a card when the dataset labelled it."""
    return label_info is not None or blocked is not None


def _snapshot_period(session: Session, snapshot_id: str) -> str:
    period = session.scalar(select(Snapshot.period).where(Snapshot.id == snapshot_id))
    if period is None:
        raise ExceptionNotFoundError("no such snapshot", details={"snapshot_id": snapshot_id})
    return period


def _line_json(row: InvoiceLine) -> dict[str, Any]:
    return {
        "id": row.id,
        "side": row.side,
        "gstin": row.gstin,
        "party_name": row.party_name,
        "invoice_no": row.invoice_no_raw,
        "invoice_date": row.invoice_date,
        "taxable_paise": row.taxable_paise,
        "igst_paise": row.igst_paise,
        "cgst_paise": row.cgst_paise,
        "sgst_paise": row.sgst_paise,
        "cess_paise": row.cess_paise,
        "total_paise": row.total_paise,
        "doc_type": row.doc_type,
        "is_rcm": row.is_rcm,
        "is_duplicate": row.is_duplicate,
        "gstin_valid": row.gstin_valid,
    }


def _engine_line(row: InvoiceLine) -> EngineLine:
    """Rebuild the engine view of a stored row (normalisation is deterministic)."""
    line = build_line(
        side=row.side,
        line_id=row.id,
        gstin=row.gstin,
        invoice_no=row.invoice_no_raw,
        invoice_date=row.invoice_date,
        taxable_paise=row.taxable_paise,
        total_paise=row.total_paise,
        igst_paise=row.igst_paise,
        cgst_paise=row.cgst_paise,
        sgst_paise=row.sgst_paise,
        cess_paise=row.cess_paise,
        doc_type=row.doc_type,
        is_rcm=row.is_rcm,
        amendment_of=row.amendment_of,
    )
    # mark_duplicates ran at ingest against the same population, so the stored
    # flag is authoritative; keep it instead of the fresh singleton view.
    object.__setattr__(line, "is_duplicate", row.is_duplicate)
    return line


def run_demo(engine: Engine, settings: Settings) -> dict[str, Any]:
    """Match both demo periods with the real engine and persist the runs."""
    from taxrecon.services.snapshots import ensure_demo_org

    org = ensure_demo_org(engine)
    thresholds = load_thresholds()
    data = dataset.build()
    ran: dict[str, Any] = {}
    with Session(engine) as session:
        for period in dataset.PERIODS:
            snapshot_ids = demo_snapshot_ids(engine, org.id, period)
            if not snapshot_ids:
                raise TaxReconError(
                    f"demo org has no parsed snapshots for {period}; call reset first"
                )
            rows = session.scalars(
                select(InvoiceLine)
                .join(Snapshot, InvoiceLine.snapshot_id == Snapshot.id)
                .where(
                    InvoiceLine.org_id == org.id,
                    Snapshot.period == period,
                    Snapshot.status == "parsed",
                )
            ).all()
            reg_rows = [r for r in rows if r.side == "register"]
            g2b_rows = [r for r in rows if r.side == "gstr2b"]

            reg_lines = [_engine_line(r) for r in reg_rows]
            g2b_lines = [_engine_line(r) for r in g2b_rows]
            result = match(reg_lines, g2b_lines, thresholds)

            # Line-level bucket counts from the outcomes, plus RCM lines which the
            # engine reports separately and the matches table cannot store.
            counts = dict.fromkeys((*BUCKETS, "rcm"), 0)
            for line in (*reg_lines, *g2b_lines):
                outcome = result.outcomes[line.line_id]
                if line.is_rcm:
                    counts["rcm"] += 1
                    continue
                counts[outcome.bucket] += 1

            eligible = 0
            for line in reg_lines:
                outcome = result.outcomes[line.line_id]
                counterpart = result.outcomes.get(outcome.counterpart_line_id or "")
                if outcome.bucket == "matched":
                    eligible += (
                        line.igst_paise + line.cgst_paise + line.sgst_paise + line.cess_paise
                    )
                elif outcome.bucket == "matched_with_diff" and counterpart is not None:
                    # Claim the lower head-wise figure (plan 05 §8.2).
                    other = next(
                        (g for g in g2b_lines if g.line_id == outcome.counterpart_line_id), None
                    )
                    if other is not None:
                        eligible += sum(
                            min(getattr(line, head), getattr(other, head))
                            for head in ("igst_paise", "cgst_paise", "sgst_paise", "cess_paise")
                        )

            run = ReconRun(
                org_id=org.id,
                period=period,
                status="completed",
                engine_version=__version__,
                rules_version=_RULES_VERSION,
                snapshot_ids_json=json.dumps(_ids_by_side(session, org.id, period)),
                summary_json=json.dumps(
                    {
                        "register_lines": len(reg_lines),
                        "gstr2b_lines": len(g2b_lines),
                        "counts": counts,
                        "eligible_itc_paise": eligible,
                        "thresholds": {
                            "t2_min_score": thresholds.t2_min_score,
                            "t2_margin": thresholds.t2_margin,
                            "date_window_days": thresholds.date_window_days,
                            "amount_tolerance_paise": thresholds.amount_tolerance_paise,
                        },
                        "demo": True,
                    }
                ),
            )
            session.add(run)
            session.flush()

            to_add: list[Match] = []
            for line in reg_lines:
                outcome = result.outcomes[line.line_id]
                if outcome.bucket == "rcm":
                    continue  # matches.bucket CHECK excludes rcm; RCM shows from lines
                counterpart_id = outcome.counterpart_line_id
                if outcome.bucket in ("matched", "matched_with_diff"):
                    to_add.append(
                        Match(
                            org_id=org.id,
                            run_id=run.id,
                            register_line_id=line.line_id,
                            gstr2b_line_id=counterpart_id,
                            bucket=outcome.bucket,
                            tier=f"T{outcome.tier}" if outcome.tier is not None else None,
                            score=outcome.score,
                            method_notes_json=json.dumps(outcome.notes),
                            tax_diff_json=json.dumps(outcome.tax_diff or {}),
                        )
                    )
                else:
                    to_add.append(
                        Match(
                            org_id=org.id,
                            run_id=run.id,
                            register_line_id=line.line_id,
                            gstr2b_line_id=None,
                            bucket=outcome.bucket,
                            tier=None,
                            score=outcome.score,
                            method_notes_json=json.dumps(outcome.notes),
                            tax_diff_json=json.dumps(outcome.tax_diff or {}),
                        )
                    )
            # 2B-side cards: rows on 2B with no register line.
            for line in g2b_lines:
                outcome = result.outcomes[line.line_id]
                if outcome.bucket == "missing":
                    to_add.append(
                        Match(
                            org_id=org.id,
                            run_id=run.id,
                            register_line_id=None,
                            gstr2b_line_id=line.line_id,
                            bucket="missing",
                            tier=None,
                            score=None,
                            method_notes_json=json.dumps(outcome.notes),
                            tax_diff_json=json.dumps({}),
                        )
                    )
            session.add_all(to_add)
            ran[period] = {
                "run_id": run.id,
                "counts": counts,
                "eligible_itc_paise": eligible,
                "register_lines": len(reg_lines),
                "gstr2b_lines": len(g2b_lines),
                "labelled": sorted({k for k in data.labels if k[0] == period}),
            }
        session.commit()
    ran["demo"] = True
    return ran


def _ids_by_side(session: Session, org_id: str, period: str) -> dict[str, list[str]]:
    reg_name, g2b_name = DEMO_SNAPSHOT_NAMES[period]
    ids: dict[str, list[str]] = {"register": [], "gstr2b": []}
    for kind, filename in (("register", reg_name), ("gstr2b", g2b_name)):
        row = session.scalar(
            select(Snapshot.id).where(
                Snapshot.org_id == org_id,
                Snapshot.period == period,
                Snapshot.filename == filename,
                Snapshot.kind == kind,
            )
        )
        if row is not None:
            ids[kind].append(row)
    return ids


def _latest_runs(engine: Engine, org_id: str) -> dict[str, ReconRun]:
    runs: dict[str, ReconRun] = {}
    with Session(engine) as session:
        for period in dataset.PERIODS:
            row = session.scalar(
                select(ReconRun)
                .where(
                    ReconRun.org_id == org_id,
                    ReconRun.period == period,
                    ReconRun.status == "completed",
                )
                .order_by(ReconRun.created_at.desc())
            )
            if row is not None:
                runs[period] = row
    return runs


def _cards_for_period(
    session: Session,
    org_id: str,
    period: str,
    run: ReconRun,
    data: dataset.DemoData,
) -> list[dict[str, Any]]:
    lines_by_id: dict[str, InvoiceLine] = {
        str(r.id): r
        for r in session.scalars(
            select(InvoiceLine)
            .join(Snapshot, InvoiceLine.snapshot_id == Snapshot.id)
            .where(InvoiceLine.org_id == org_id, Snapshot.period == period)
        )
    }
    matches = session.scalars(select(Match).where(Match.run_id == run.id)).all()
    cards: list[dict[str, Any]] = []
    seen_lines: set[str] = set()
    for m in matches:
        reg_line = lines_by_id.get(m.register_line_id or "")
        g2b_line = lines_by_id.get(m.gstr2b_line_id or "")
        primary = reg_line or g2b_line
        counterpart = g2b_line if reg_line is not None else reg_line
        if primary is None:
            continue
        seen_lines.add(primary.id)
        key = (period, primary.side, primary.invoice_no_raw)
        info = data.labels.get(key)
        blocked = data.blocked.get(key)
        if m.bucket not in _CARD_BUCKETS and not _cards_for_line(info, blocked):
            continue
        cards.append(
            {
                "id": str(m.id),
                "bucket": m.bucket,
                "tier": m.tier,
                "score": m.score,
                "label": info.label if info else None,
                "label_note": info.note if info else None,
                "recommended_action": info.action if info else "manual_review",
                "blocked_category": blocked,
                "primary": _line_json(primary),
                "counterpart": _line_json(counterpart) if counterpart else None,
                "tax_diff": json.loads(m.tax_diff_json or "{}"),
                "eligible_paise": None,
                "confidence": 1.0,
                "label_source": "deterministic",
                "diagnosis": None,
            }
        )
    # RCM exception cards come straight from the invoice lines (the matches
    # table cannot hold the rcm bucket).
    for row in lines_by_id.values():
        if row.is_rcm and row.id not in seen_lines:
            info = data.labels.get((period, row.side, row.invoice_no_raw))
            cards.append(
                {
                    "id": f"rcm:{row.id}",
                    "bucket": "rcm",
                    "tier": None,
                    "score": None,
                    "label": info.label if info else "rcm_entry",
                    "label_note": info.note if info else None,
                    "recommended_action": info.action if info else "manual_review",
                    "blocked_category": None,
                    "primary": _line_json(row),
                    "counterpart": None,
                    "tax_diff": {},
                    "eligible_paise": None,
                    "confidence": 1.0,
                    "label_source": "deterministic",
                    "diagnosis": None,
                }
            )
    return cards


def reset_and_run(engine: Engine, settings: Settings) -> dict[str, Any]:
    """Wipe, reseed, run the engine and return the fresh state (POST /reset)."""
    reset_demo_org(engine, settings)
    run_demo(engine, settings)
    return demo_state(engine, settings)


def demo_state(engine: Engine, settings: Settings, period: str | None = None) -> dict[str, Any]:
    """Full state payload for the /demo page (plan 05 §12.1)."""
    from taxrecon.services.snapshots import ensure_demo_org

    org = ensure_demo_org(engine)
    runs = _latest_runs(engine, org.id)
    if not runs:
        reset_demo_org(engine, settings)
        run_demo(engine, settings)
        runs = _latest_runs(engine, org.id)
    data = dataset.build()
    periods = list(dataset.PERIODS)
    selected = period if period in periods else periods[0]
    run = runs.get(selected)
    cards: list[dict[str, Any]] = []
    kpis: dict[str, Any] = {}
    run_info: dict[str, Any] | None = None
    if run is not None:
        with Session(engine) as session:
            cards = _cards_for_period(session, org.id, selected, run, data)
        summary = json.loads(run.summary_json or "{}")
        counts = summary.get("counts", {})
        kpis = {
            "register_lines": summary.get("register_lines", 0),
            "gstr2b_lines": summary.get("gstr2b_lines", 0),
            "matched": counts.get("matched", 0),
            "matched_with_diff": counts.get("matched_with_diff", 0),
            "open": counts.get("open", 0),
            "missing": counts.get("missing", 0),
            "ambiguous": counts.get("ambiguous", 0),
            "rcm": counts.get("rcm", 0),
            "eligible_itc_paise": summary.get("eligible_itc_paise", 0),
        }
        run_info = {
            "id": run.id,
            "period": run.period,
            "engine_version": run.engine_version,
            "rules_version": run.rules_version,
            "finished_at": run.finished_at.isoformat() if run.finished_at else None,
        }
    buckets_payload = [
        {"key": key, "label": _BUCKET_LABELS[key], "count": kpis.get(key, 0)}
        for key in (*BUCKETS, "rcm")
    ]
    return {
        "demo": True,
        "org": {"id": org.id, "name": org.name, "kind": org.kind},
        "synthetic": True,
        "periods": periods,
        "period": selected,
        "kpis": kpis,
        "buckets": buckets_payload,
        "exceptions": cards,
        "diagnosis": {
            "provider": "Groq",
            "available": False,
            "allowance": DIAGNOSIS_ALLOWANCE,
            "reason": DIAGNOSIS_REASON,
        },
        "run": run_info,
    }


def get_exception(engine: Engine, settings: Settings, exception_id: str) -> dict[str, Any]:
    """One exception card's detail: both sides, evidence, label, action."""
    from taxrecon.services.snapshots import ensure_demo_org

    org = ensure_demo_org(engine)
    if exception_id.startswith("rcm:"):
        line_id = exception_id[4:]
        with Session(engine) as session:
            row = session.get(InvoiceLine, line_id)
            if row is None or row.org_id != org.id or not row.is_rcm:
                raise ExceptionNotFoundError("no such exception", details={"id": exception_id})
            period = _snapshot_period(session, row.snapshot_id)
            data = dataset.build()
            info = data.labels.get((period, row.side, row.invoice_no_raw))
            blocked = data.blocked.get((period, row.side, row.invoice_no_raw))
            return {
                "demo": True,
                "id": exception_id,
                "bucket": "rcm",
                "tier": None,
                "score": None,
                "label": info.label if info else "rcm_entry",
                "label_note": info.note if info else None,
                "recommended_action": info.action if info else "manual_review",
                "blocked_category": blocked,
                "primary": _line_json(row),
                "counterpart": None,
                "tax_diff": {},
                "eligible_paise": None,
                "confidence": 1.0,
                "label_source": "deterministic",
                "diagnosis": None,
                "evidence": [_evidence(row)],
            }
    with Session(engine) as session:
        match_row = session.get(Match, exception_id)
        if match_row is None or match_row.org_id != org.id:
            raise ExceptionNotFoundError("no such exception", details={"id": exception_id})
        reg_row = (
            session.get(InvoiceLine, match_row.register_line_id)
            if match_row.register_line_id
            else None
        )
        g2b_row = (
            session.get(InvoiceLine, match_row.gstr2b_line_id) if match_row.gstr2b_line_id else None
        )
        primary = reg_row or g2b_row
        if primary is None:
            raise ExceptionNotFoundError("no such exception", details={"id": exception_id})
        period = _snapshot_period(session, primary.snapshot_id)
        data = dataset.build()
        info = data.labels.get((period, primary.side, primary.invoice_no_raw))
        blocked = data.blocked.get((period, primary.side, primary.invoice_no_raw))
        counterpart = g2b_row if reg_row is not None else reg_row
        return {
            "demo": True,
            "id": exception_id,
            "bucket": match_row.bucket,
            "tier": match_row.tier,
            "score": match_row.score,
            "label": info.label if info else None,
            "label_note": info.note if info else None,
            "recommended_action": info.action if info else "manual_review",
            "blocked_category": blocked,
            "primary": _line_json(primary),
            "counterpart": _line_json(counterpart) if counterpart else None,
            "tax_diff": json.loads(match_row.tax_diff_json or "{}"),
            "eligible_paise": None,
            "confidence": 1.0,
            "label_source": "deterministic",
            "diagnosis": None,
            "evidence": [_evidence(r) for r in (reg_row, g2b_row) if r is not None],
        }


def _evidence(row: InvoiceLine) -> dict[str, Any]:
    return {
        "side": row.side,
        "source_row_no": row.source_row_no,
        "gstin": row.gstin,
        "party_name": row.party_name,
        "invoice_no": row.invoice_no_raw,
        "invoice_date": row.invoice_date,
        "taxable_paise": row.taxable_paise,
        "igst_paise": row.igst_paise,
        "cgst_paise": row.cgst_paise,
        "sgst_paise": row.sgst_paise,
        "cess_paise": row.cess_paise,
        "total_paise": row.total_paise,
        "doc_type": row.doc_type,
        "is_rcm": row.is_rcm,
        "is_duplicate": row.is_duplicate,
    }
