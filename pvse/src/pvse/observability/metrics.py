"""Prometheus metrics definitions."""

from prometheus_client import Counter, Gauge, Histogram

# API metrics
API_REQUESTS_TOTAL = Counter(
    "pvse_api_requests_total",
    "Total API requests",
    ["method", "path", "status_code"],
)

API_REQUEST_DURATION_SECONDS = Histogram(
    "pvse_api_request_duration_seconds",
    "API request duration",
    ["method", "path"],
)

# VSDL validation metrics
VSDL_VALIDATIONS_TOTAL = Counter(
    "pvse_vsdl_validations_total",
    "VSDL validations",
    ["result", "error_code"],
)

# Asset metrics
ASSET_VERSIONS_TOTAL = Counter(
    "pvse_asset_versions_total",
    "Asset versions created",
    ["type", "status"],
)

# Render job metrics
RENDER_JOBS_TOTAL = Counter(
    "pvse_render_jobs_total",
    "Render jobs by outcome",
    ["renderer", "profile", "status"],
)

RENDER_DURATION_SECONDS = Histogram(
    "pvse_render_duration_seconds",
    "Render duration",
    ["renderer", "profile"],
)

RENDER_FRAMES_TOTAL = Counter(
    "pvse_render_frames_total",
    "Frames rendered",
    ["renderer", "status"],
)

# Cache metrics
CACHE_HITS_TOTAL = Counter(
    "pvse_cache_hits_total",
    "Cache hits",
    ["cache_type"],
)

CACHE_MISSES_TOTAL = Counter(
    "pvse_cache_misses_total",
    "Cache misses",
    ["cache_type"],
)

# Sandbox metrics
SANDBOX_WORKERS_ACTIVE = Gauge(
    "pvse_sandbox_workers_active",
    "Active sandbox workers",
    ["pool"],
)

SANDBOX_WORKERS_MAX = Gauge(
    "pvse_sandbox_workers_max",
    "Max sandbox workers",
    ["pool"],
)

# Database metrics
DB_CONNECTIONS_ACTIVE = Gauge(
    "pvse_db_connections_active",
    "Active database connections",
    ["pool"],
)

# Queue metrics
QUEUE_DEPTH = Gauge(
    "pvse_queue_depth",
    "Jobs waiting in queue",
    ["queue_name"],
)


def setup_metrics() -> None:
    """Initialize metrics (no-op, metrics are module-level)."""
    pass


__all__ = [
    "API_REQUESTS_TOTAL",
    "API_REQUEST_DURATION_SECONDS",
    "VSDL_VALIDATIONS_TOTAL",
    "ASSET_VERSIONS_TOTAL",
    "RENDER_JOBS_TOTAL",
    "RENDER_DURATION_SECONDS",
    "RENDER_FRAMES_TOTAL",
    "CACHE_HITS_TOTAL",
    "CACHE_MISSES_TOTAL",
    "SANDBOX_WORKERS_ACTIVE",
    "SANDBOX_WORKERS_MAX",
    "DB_CONNECTIONS_ACTIVE",
    "QUEUE_DEPTH",
    "setup_metrics",
]