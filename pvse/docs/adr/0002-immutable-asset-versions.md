# ADR 0002: Immutable Asset Versions

## Status
Accepted

## Context
Changing a character design should not silently alter every scene that uses it. We need immutable, versioned assets with explicit approval gates.

## Decision
Assets have permanent UUID identities. Versions are immutable once created (no UPDATE on approved versions). Semantic versioning (vMAJOR.MINOR.PATCH) with approval gates. Scenes reference exact asset_id + version.

## Consequences
- **Positive**: Visual consistency; audit trail; incremental rendering; safe editing.
- **Negative**: More storage; version management complexity; migration path needed for updates.

## Related
- ADR 0001: VSDL Renderer Independence
- ADR 0003: Sandboxed Rendering