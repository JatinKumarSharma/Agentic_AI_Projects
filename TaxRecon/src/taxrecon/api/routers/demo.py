"""Demo workspace endpoints (plan 05 §12.1, P6b-03).

Every successful response carries `"demo": true` and `synthetic: true`. Guests
get the seeded demo org; sign-in has not landed yet (P6a), so like the snapshot
routes these act on the bootstrapped demo org. The diagnosis endpoint is
deliberately absent until the agent layer (P3/P4) exists — `state.diagnosis`
explains this instead of pretending.
"""

from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter, Request

from taxrecon.api.deps import get_engine
from taxrecon.api.errors import TaxReconError
from taxrecon.config import get_settings
from taxrecon.demo.service import demo_state, get_exception, reset_and_run, run_demo

router = APIRouter(prefix="/demo", tags=["demo"])

_PERIOD = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def _check_period(period: str) -> str:
    if not _PERIOD.match(period):
        raise TaxReconError(f"period must be YYYY-MM, got {period!r}")
    return period


@router.post("/enter")
def enter_demo(request: Request) -> dict[str, Any]:
    """Idempotently seed the demo org and return the current state."""
    engine = get_engine(request)
    settings = get_settings()
    return reset_and_run(engine, settings)


@router.get("/state")
def state(request: Request, period: str | None = None) -> dict[str, Any]:
    if period is not None:
        _check_period(period)
    return demo_state(get_engine(request), get_settings(), period)


@router.post("/run")
def run(request: Request) -> dict[str, Any]:
    """Re-run the engine on the seeded snapshots for both periods."""
    engine = get_engine(request)
    settings = get_settings()
    run_demo(engine, settings)
    return demo_state(engine, settings)


@router.post("/reset")
def reset(request: Request) -> dict[str, Any]:
    """Wipe and reseed the demo org, then run the engine again."""
    engine = get_engine(request)
    settings = get_settings()
    return reset_and_run(engine, settings)


@router.get("/exceptions/{exception_id}")
def exception_detail(request: Request, exception_id: str) -> dict[str, Any]:
    return get_exception(get_engine(request), get_settings(), exception_id)
