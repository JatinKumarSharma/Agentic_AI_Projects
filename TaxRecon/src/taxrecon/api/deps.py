"""FastAPI dependencies: lazily created, migrated DB engine (plan 05 P1-02)."""

from __future__ import annotations

from typing import cast

from fastapi import Request
from sqlalchemy import Engine

from taxrecon.config import get_settings
from taxrecon.db.engine import create_db_engine, resolve_database_url
from taxrecon.db.migrate import upgrade_head


def get_engine(request: Request) -> Engine:
    """Create and migrate the app engine on first use; keep it on app.state."""
    engine = cast(Engine | None, getattr(request.app.state, "engine", None))
    if engine is None:
        url = resolve_database_url(get_settings())
        engine = create_db_engine(url)
        upgrade_head(url)
        request.app.state.engine = engine
    return engine
