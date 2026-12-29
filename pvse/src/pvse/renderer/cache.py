"""Render cache key computation."""

import hashlib
import json
from typing import Any, Dict


def compute_cache_key(
    vsdl_document: Dict[str, Any],
    asset_checksums: str,
    renderer_id: str,
    renderer_version: str,
    profile_name: str,
) -> str:
    """Compute a content-addressable cache key."""
    canonical = json.dumps(vsdl_document, sort_keys=True)
    hash_input = (
        f"{canonical}:{asset_checksums}:{renderer_id}:{renderer_version}:{profile_name}"
    )
    return "sha256:" + hashlib.sha256(hash_input.encode()).hexdigest()


__all__ = ["compute_cache_key"]