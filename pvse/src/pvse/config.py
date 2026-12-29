"""Application configuration using Pydantic Settings.

All configuration comes from environment variables with sensible defaults.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="PVSE_",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "pvse"
    app_env: str = "development"
    app_debug: bool = False
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_workers: int = 4

    # Security
    api_key: str = ""  # Owner key (PVSE_API_KEY); empty means local dev, unauthenticated
    api_key_salt: str = "pvse_change_me_in_production"
    session_secret_key: str = "pvse_change_me_in_production"

    # Database
    database_url: str = "postgresql+asyncpg://pvse:pvse@localhost:5432/pvse"
    db_pool_size: int = 10
    db_max_overflow: int = 20

    # Cache & Queue
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/0"

    # Storage
    storage_backend: str = "local"
    local_storage_path: str = "./data/storage"
    max_upload_size_mb: int = 50

    # Sandbox
    sandbox_cpu_limit: str = "2"
    sandbox_memory_limit: str = "4g"
    sandbox_wall_time_preview: int = 1800
    sandbox_wall_time_master: int = 14400
    sandbox_worker_pool_size: int = 4

    # Renderer
    renderer_default: str = "remotion"
    renderer_remotion_path: str = "/app/renderer"
    render_version: str = "1.0.0"

    # Observability
    prometheus_port: int = 9090
    otel_exporter_otlp_endpoint: str = "http://localhost:4317"
    log_level: str = "INFO"


_settings: Settings | None = None


def get_settings() -> Settings:
    """Get cached application settings."""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings


def reset_settings() -> None:
    """Reset settings (for testing)."""
    global _settings
    _settings = None