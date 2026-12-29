"""Asset path resolver for Remotion adapter.

Maps asset_id + version to filesystem paths inside the renderer container.
"""

from typing import Dict, Optional


class AssetResolver:
    """Resolves asset references to file paths."""

    def __init__(self, asset_map: Dict[str, str]):
        self._map = asset_map

    def resolve(self, asset_id: str, version: str) -> str:
        """Resolve an asset reference to a file path."""
        key = f"{asset_id}:{version}"
        if key not in self._map:
            raise KeyError(f"Asset {key} not found in resolver map")
        return self._map[key]


__all__ = ["AssetResolver"]