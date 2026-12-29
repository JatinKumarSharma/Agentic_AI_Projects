"""cgroups v2 resource limits for sandbox workers."""

from dataclasses import dataclass

from pvse.config import Settings


@dataclass(frozen=True)
class SandboxLimits:
    """Resource limits for a sandbox worker."""

    cpu_cores: float = 2.0
    memory_mb: int = 4096
    max_pids: int = 100
    disk_mb: int = 2048
    wall_time_seconds: int = 1800


def limits_from_settings(settings: Settings) -> SandboxLimits:
    """Create SandboxLimits from application settings."""
    return SandboxLimits(
        cpu_cores=float(settings.sandbox_cpu_limit),
        memory_mb=int(settings.sandbox_memory_limit.replace("g", "000")),
        wall_time_seconds=settings.sandbox_wall_time_preview,
    )


__all__ = ["SandboxLimits", "limits_from_settings"]