"""Seed the demo org with the synthetic dataset (plan 05 P6b-03).

`reset_demo_org` wipes the demo org's snapshots, runs, matches and jobs and
re-uploads the two-period dataset through the real `SnapshotStore`, so the demo
runs the actual parsers, normaliser and match engine — no shortcuts. Idempotent:
safe to call from `POST /api/v1/demo/reset` and when the demo has no data yet.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import Engine, delete, select
from sqlalchemy.orm import Session

from taxrecon.config import Settings
from taxrecon.demo import dataset
from taxrecon.models.foundation import InvoiceLine, Job, Match, ReconRun, Snapshot
from taxrecon.services.snapshots import SnapshotStore, ensure_demo_org

DEMO_SNAPSHOT_NAMES: dict[str, tuple[str, str]] = {
    "2026-09": ("demo-register-2026-09.csv", "demo-gstr2b-2026-09.json"),
    "2026-10": ("demo-register-2026-10.csv", "demo-gstr2b-2026-10.json"),
}


def wipe_demo_org(engine: Engine, org_id: str) -> None:
    """Delete everything the demo org owns, in foreign-key order."""
    with Session(engine) as session:
        session.execute(delete(Match).where(Match.org_id == org_id))
        session.execute(delete(Job).where(Job.org_id == org_id))
        session.execute(delete(InvoiceLine).where(InvoiceLine.org_id == org_id))
        session.execute(delete(ReconRun).where(ReconRun.org_id == org_id))
        session.execute(delete(Snapshot).where(Snapshot.org_id == org_id))
        session.commit()


def upload_demo_dataset(engine: Engine, settings: Settings, org_id: str) -> dict[str, Any]:
    """Push the fixture files through the real SnapshotStore; returns row counts."""
    store = SnapshotStore(engine, settings)
    data = dataset.build()
    uploaded: dict[str, dict[str, int]] = {}
    for period, (reg_name, g2b_name) in DEMO_SNAPSHOT_NAMES.items():
        reg = store.store(org_id, "register", period, reg_name, dataset.register_csv(data, period))
        g2b = store.store(org_id, "gstr2b", period, g2b_name, dataset.gstr2b_json(data, period))
        uploaded[period] = {
            "register": reg.rows,
            "rejected_register": reg.rejected,
            "gstr2b": g2b.rows,
        }
    return uploaded


def reset_demo_org(engine: Engine, settings: Settings) -> dict[str, Any]:
    """Drop and re-seed everything belonging to the demo org."""
    org = ensure_demo_org(engine)
    wipe_demo_org(engine, org.id)
    uploaded = upload_demo_dataset(engine, settings, org.id)
    return {"org_id": org.id, "uploaded": uploaded, "manifest": dataset.manifest()}


def demo_snapshot_ids(engine: Engine, org_id: str, period: str) -> list[str]:
    with Session(engine) as session:
        rows = session.scalars(
            select(Snapshot.id).where(
                Snapshot.org_id == org_id, Snapshot.period == period, Snapshot.status == "parsed"
            )
        ).all()
    return list(rows)
