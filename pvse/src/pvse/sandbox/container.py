"""Sandbox container management (Docker/podman wrapper).

Phase 0: Interface definition. Phase 1+: Actual container orchestration.
"""

from abc import ABC, abstractmethod
from typing import Any


class ContainerRuntime(ABC):
    """Abstract container runtime for sandboxed rendering."""

    @abstractmethod
    async def start_container(
        self,
        image: str,
        environment: dict[str, Any],
        volumes: dict[str, Any],
        limits: dict[str, Any],
    ) -> str:
        """Start a container and return its ID."""

    @abstractmethod
    async def stop_container(self, container_id: str) -> bool:
        """Stop a container."""

    @abstractmethod
    async def get_logs(self, container_id: str) -> str:
        """Get container logs."""


class MockContainerRuntime(ContainerRuntime):
    """Mock container runtime for Phase 0 development."""

    async def start_container(
        self,
        image: str,
        environment: dict[str, Any],
        volumes: dict[str, Any],
        limits: dict[str, Any],
    ) -> str:
        return "mock-container-id"

    async def stop_container(self, container_id: str) -> bool:
        return True

    async def get_logs(self, container_id: str) -> str:
        return ""


__all__ = ["ContainerRuntime", "MockContainerRuntime"]