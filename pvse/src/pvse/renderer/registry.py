"""Renderer registry - registry of available renderer adapters."""

from typing import Dict, List, Optional

from pvse.renderer.interface import RendererAdapter


class RendererRegistry:
    """Registry of renderer adapters keyed by renderer_id."""

    def __init__(self, adapters: Optional[List[RendererAdapter]] = None):
        self._adapters: Dict[str, RendererAdapter] = {}
        for adapter in adapters or []:
            self.register(adapter)

    def register(self, adapter: RendererAdapter) -> None:
        """Register an adapter (overwrites any existing adapter with the same id)."""
        self._adapters[adapter.renderer_id] = adapter

    def get(self, renderer_id: str) -> Optional[RendererAdapter]:
        """Get an adapter by renderer_id."""
        return self._adapters.get(renderer_id)

    def list(self) -> List[RendererAdapter]:
        """List all registered adapters."""
        return list(self._adapters.values())

    def select(self, profile_name: str) -> Optional[RendererAdapter]:
        """Select the first adapter that supports the given profile."""
        for adapter in self._adapters.values():
            if profile_name in adapter.supported_profiles:
                return adapter
        return None


def create_default_registry() -> RendererRegistry:
    """Create a registry with the default engine adapters.

    Rive is listed first: it is the preferred engine for the target
    output — vector motion graphics supporting both 2D and 3D.
    """
    from pvse.renderer.rive.adapter import RiveAdapter
    from pvse.renderer.remotion.adapter import RemotionAdapter
    from pvse.renderer.blender.adapter import BlenderAdapter
    from pvse.renderer.manim.adapter import ManimAdapter

    return RendererRegistry([
        RiveAdapter(),
        RemotionAdapter(),
        BlenderAdapter(),
        ManimAdapter(),
    ])


__all__ = ["RendererRegistry", "create_default_registry"]
