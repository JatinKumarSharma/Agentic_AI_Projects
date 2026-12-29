"""Content-addressable render cache.

Caches render outputs keyed by a hash of scene + assets + renderer + profile.
Enables incremental rendering - unchanged scenes are not re-rendered.
"""

import hashlib
import inspect
import json
from typing import Any, Dict, Optional

from pvse.storage.repositories.render_job_repository import RenderJobRepository


class ContentCache:
    """Content-addressable cache for render outputs."""

    def __init__(self, render_job_repository: RenderJobRepository) -> None:
        self._repo = render_job_repository

    def compute_key(
        self,
        vsdl_document: Dict[str, Any],
        asset_checksums: str,
        renderer_id: str,
        renderer_version: str,
        profile_name: str,
    ) -> str:
        """Compute a content-addressable cache key."""
        canonical = json.dumps(vsdl_document, sort_keys=True)
        hash_input = f"{canonical}:{asset_checksums}:{renderer_id}:{renderer_version}:{profile_name}"
        return "sha256:" + hashlib.sha256(hash_input.encode()).hexdigest()

    async def lookup(self, input_hash: str) -> Optional[Dict[str, Any]]:
        """Look up a completed cached render job by input hash."""
        raw: Any = self._repo.get_by_input_hash(input_hash)
        if inspect.isawaitable(raw):
            raw = await raw
        if not isinstance(raw, dict):
            return None
        if raw.get("status", "completed") != "completed":
            return None
        return raw

    def store(
        self,
        input_hash: str,
        job_data: Dict[str, Any],
    ) -> None:
        """Store a render job result in the cache."""
        # The cache is the render_jobs table itself; jobs with the same
        # input_hash and completed status are cache hits.
        pass

    async def is_cache_hit(self, input_hash: str) -> bool:
        """Check if a cache entry exists and is completed."""
        job = await self.lookup(input_hash)
        return job is not None and job.get("status") == "completed"


__all__ = ["ContentCache"]
