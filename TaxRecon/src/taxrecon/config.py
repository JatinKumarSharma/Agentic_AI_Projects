"""Runtime configuration (ADR-0002: env-var driven, no secrets in code)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="TAXRECON_", env_file=".env", extra="ignore")

    edition: str = "self_host"  # self_host | hosted
    env: str = "dev"  # dev | production
    log_level: str = "INFO"
    secret_key: str = Field(default="dev-only-change-me", min_length=1)
    signup_mode: str = "open"
    data_dir: Path = Path("data")
    # Plan 05 §15.2: plain DATABASE_URL (Neon pooled Postgres); unset -> SQLite in data_dir.
    database_url: str | None = Field(
        default=None, validation_alias=AliasChoices("DATABASE_URL", "TAXRECON_DATABASE_URL")
    )
    # Hosted demo platform-LLM quota switches (ADR-0005); off by default.
    platform_llm_enabled: bool = False
    platform_guest_requests_per_day: int = 10
    platform_exceptions_per_request: int = 2
    # Upload and storage caps (plan 05 §11); 0 disables the per-org storage cap.
    upload_max_mb: int = 10
    storage_per_org_mb: int = 0
    # Snapshot bytes at rest: fs (<data>/snapshots/<org>/<period>/<sha>) or db (hosted demo).
    snapshot_storage: str = "fs"
    # Built SPA directory served by FastAPI (ADR-0006); unset -> <project>/frontend/dist.
    frontend_dist: Path | None = None


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
