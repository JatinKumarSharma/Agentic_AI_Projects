"""Base class for external-engine renderer adapters (Blender, Manim, Rive).

These adapters follow the RendererAdapter contract, but their engines are
external processes (Blender, Manim, Rive binaries) that are not available
in the dev environment. Rendering methods report the engine as unavailable;
validation, estimation, and compilation logic are fully implemented.
"""

from pathlib import Path
from typing import Any, Dict

from pvse.renderer.interface import RenderProfile, RenderResult, RendererAdapter


class ExternalEngineAdapter(RendererAdapter):
    """Base for adapters that shell out to an external engine binary."""

    def __init__(self, engine_command: str = ""):
        self._engine_command = engine_command

    async def render_preview(
        self,
        job_id: str,
        compiled: Dict[str, Any],
        profile: RenderProfile,
        output_dir: Path,
    ) -> RenderResult:
        """Render a preview using the external engine (stub)."""
        return self._engine_unavailable(job_id)

    async def render_final(
        self,
        job_id: str,
        compiled: Dict[str, Any],
        profile: RenderProfile,
        output_dir: Path,
    ) -> RenderResult:
        """Render final-quality output using the external engine (stub)."""
        return self._engine_unavailable(job_id)

    async def cancel(self, job_id: str) -> bool:
        """Cancel a running render job (stub)."""
        return False

    async def get_status(self, job_id: str) -> RenderResult:
        """Get current render job status (stub)."""
        return self._engine_unavailable(job_id)

    async def cleanup(self, job_id: str) -> None:
        """Release temporary resources for a job (stub)."""
        pass

    def _engine_unavailable(self, job_id: str) -> RenderResult:
        """Build the failure result used when the external engine is missing."""
        return RenderResult(
            job_id=job_id,
            status="failed",
            output_uri=None,
            frames_rendered=0,
            duration_seconds=0.0,
            peak_memory_mb=0,
            errors=[f"Engine '{self.renderer_id}' is not installed on this host"],
            warnings=[],
            metadata={"renderer": self.renderer_id},
        )


__all__ = ["ExternalEngineAdapter"]
