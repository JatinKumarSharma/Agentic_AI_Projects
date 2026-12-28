"""Engine and session factories bound to the current Settings."""

from __future__ import annotations

from functools import lru_cache

from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from taxrecon.config import get_settings
from taxrecon.db.engine import create_db_engine, resolve_database_url


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    return create_db_engine(resolve_database_url(get_settings()))


@lru_cache(maxsize=1)
def get_session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), expire_on_commit=False, autoflush=False)


def reset_engine() -> None:
    """Drop the cached engine and session factory (tests switch TAXRECON_DATA_DIR)."""
    if get_engine.cache_info().currsize:
        get_engine().dispose()
    get_session_factory.cache_clear()
    get_engine.cache_clear()
