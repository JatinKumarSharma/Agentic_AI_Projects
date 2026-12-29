"""Sandbox security context and restrictions."""

from dataclasses import dataclass


@dataclass(frozen=True)
class SecurityContext:
    """Security restrictions for sandbox execution."""

    no_network: bool = True
    read_only_assets: bool = True
    no_host_filesystem: bool = True
    non_root_user: bool = True
    seccomp_profile: bool = True
    apparmor_profile: bool = True
    max_processes: int = 100
    tmpfs_size_mb: int = 2048


default_security_context = SecurityContext()


__all__ = ["SecurityContext", "default_security_context"]