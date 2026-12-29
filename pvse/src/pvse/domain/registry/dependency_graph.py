"""Asset dependency graph - directed acyclic graph of asset version dependencies.

Tracks which asset versions depend on which others, enabling
invalidation propagation when assets change.
"""

from typing import Dict, Set

from pvse.storage.repositories.asset_version_repository import AssetVersionRepository


class DependencyGraph:
    """Manages asset version dependencies as a DAG."""

    def __init__(self, version_repository: AssetVersionRepository):
        self._repo = version_repository
        self._cache: Dict[str, Set[str]] = {}
        self._cache_dirty = True

    async def add_dependency(
        self,
        source_version_id: str,
        target_version_id: str,
        dependency_type: str = "requires",
    ) -> None:
        """Add a dependency edge: source depends on target."""
        if source_version_id == target_version_id:
            raise ValueError("Cannot create self-dependency")

        await self._repo.add_dependency(
            source_version_id=source_version_id,
            target_version_id=target_version_id,
            dependency_type=dependency_type,
        )
        self._cache_dirty = True

    async def get_dependents(self, version_id: str) -> Set[str]:
        """Get all asset versions that directly or indirectly depend on the given version."""
        if self._cache_dirty:
            await self._rebuild_cache()

        return self._cache.get(version_id, set())

    async def get_dependencies(self, version_id: str) -> Set[str]:
        """Get all asset versions that the given version directly or indirectly depends on."""
        return await self._repo.get_dependencies(version_id)

    async def has_cycle(self) -> bool:
        """Check if the dependency graph contains a cycle."""
        return bool(await self._repo.has_cycle())

    async def _rebuild_cache(self) -> None:
        """Rebuild the transitive closure cache."""
        self._cache = await self._repo.get_transitive_closure()
        self._cache_dirty = False


__all__ = ["DependencyGraph"]
