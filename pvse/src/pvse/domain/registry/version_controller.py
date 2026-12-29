"""Version controller - manages semantic versioning and approval gating.

Enforces immutable version rules and semantic versioning policies.
"""

import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from pvse.storage.repositories.asset_version_repository import AssetVersionRepository


@dataclass(frozen=True)
class VersionBump:
    """A version bump recommendation."""

    current: str
    recommended: str
    bump_type: str  # "patch", "minor", "major"
    reason: str


class VersionController:
    """Controls asset versioning with semver rules and approval gating."""

    SEMVER_PATTERN = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")

    def __init__(self, version_repository: AssetVersionRepository):
        self._repo = version_repository

    def parse_version(self, version: str) -> tuple[int, int, int]:
        """Parse a semver string into (major, minor, patch)."""
        match = self.SEMVER_PATTERN.match(version)
        if not match:
            raise ValueError(f"Invalid version format: {version}")
        return int(match.group(1)), int(match.group(2)), int(match.group(3))

    def bump_version(
        self,
        current: str,
        bump_type: str,
    ) -> str:
        """Bump a version by patch, minor, or major."""
        major, minor, patch = self.parse_version(current)

        if bump_type == "patch":
            return f"v{major}.{minor}.{patch + 1}"
        elif bump_type == "minor":
            return f"v{major}.{minor + 1}.0"
        elif bump_type == "major":
            return f"v{major + 1}.0.0"
        else:
            raise ValueError(f"Invalid bump type: {bump_type}")

    def recommend_bump(
        self,
        current: str,
        change_description: str,
    ) -> VersionBump:
        """Recommend a version bump based on change description."""
        desc_lower = change_description.lower()

        if any(word in desc_lower for word in ["breaking", "incompatible", "remove", "rename"]):
            bump_type = "major"
        elif any(word in desc_lower for word in ["add", "new", "feature", "pose", "expression"]):
            bump_type = "minor"
        else:
            bump_type = "patch"

        recommended = self.bump_version(current, bump_type)
        return VersionBump(
            current=current,
            recommended=recommended,
            bump_type=bump_type,
            reason=change_description,
        )

    async def is_approved(self, version_id: str) -> bool:
        """Check if a version is approved."""
        version = await self._repo.get_by_id(version_id)
        return version is not None and version["status"] == "approved"

    async def get_approved_versions(self, asset_id: str) -> List[Dict[str, Any]]:
        """Get all approved versions for an asset."""
        return await self._repo.get_approved_versions(asset_id)

    async def can_use_in_scene(self, version_id: str) -> bool:
        """Check if a version can be referenced in a scene (must be approved)."""
        return await self.is_approved(version_id)


__all__ = ["VersionController", "VersionBump"]