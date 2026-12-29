"""Renderer adapter abstract interface.

All render adapters (Remotion, Blender, Manim, etc.) must implement this
contract. The main application never imports a specific renderer directly.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional


@dataclass(frozen=True)
class RenderProfile:
    """Render profile defining resolution, quality, and output settings."""

    name: str
    width: int
    height: int
    frame_rate: int
    quality_preset: str
    enable_effects: bool
    enable_shadows: bool
    sample_rate: int = 48000


@dataclass(frozen=True)
class RenderEstimate:
    """Estimated render cost before execution."""

    estimated_frames: int
    estimated_cpu_seconds: float
    peak_memory_mb: int
    temp_storage_mb: int
    supported: bool
    warnings: List[str]


@dataclass(frozen=True)
class RenderResult:
    """Result of a render operation."""

    job_id: str
    status: str  # "completed" | "failed" | "cancelled"
    output_uri: Optional[str]
    frames_rendered: int
    duration_seconds: float
    peak_memory_mb: int
    errors: List[str]
    warnings: List[str]
    metadata: Dict[str, Any]


class RendererAdapter(ABC):
    """Abstract base class for all renderer adapters."""

    @property
    @abstractmethod
    def renderer_id(self) -> str:
        """Unique renderer identifier (e.g., 'remotion', 'blender', 'manim')."""

    @property
    @abstractmethod
    def supported_profiles(self) -> List[str]:
        """List of supported render profile names."""

    @property
    @abstractmethod
    def capabilities(self) -> Dict[str, Any]:
        """Renderer capabilities and supported features."""

    @abstractmethod
    def validate(self, scene_doc: Dict[str, Any]) -> List[str]:
        """Return list of unsupported feature descriptions. Empty = fully supported."""

    @abstractmethod
    def estimate(self, scene_doc: Dict[str, Any], profile: RenderProfile) -> RenderEstimate:
        """Estimate render cost without executing."""

    @abstractmethod
    def compile(
        self,
        scene_doc: Dict[str, Any],
        asset_resolver: Callable[[str, str], str],
    ) -> Dict[str, Any]:
        """Compile VSDL document to renderer-specific intermediate representation."""

    @abstractmethod
    async def render_preview(
        self,
        job_id: str,
        compiled: Dict[str, Any],
        profile: RenderProfile,
        output_dir: Path,
    ) -> RenderResult:
        """Render a low-cost preview."""

    @abstractmethod
    async def render_final(
        self,
        job_id: str,
        compiled: Dict[str, Any],
        profile: RenderProfile,
        output_dir: Path,
    ) -> RenderResult:
        """Render final-quality output."""

    @abstractmethod
    async def cancel(self, job_id: str) -> bool:
        """Cancel a running render job."""

    @abstractmethod
    async def get_status(self, job_id: str) -> RenderResult:
        """Get current render job status."""

    @abstractmethod
    async def cleanup(self, job_id: str) -> None:
        """Release temporary resources for a job."""


__all__ = [
    "RendererAdapter",
    "RenderProfile",
    "RenderEstimate",
    "RenderResult",
]