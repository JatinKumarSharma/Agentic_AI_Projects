# Asset Pipeline Guide

## Overview

The asset registry manages immutable, versioned visual assets with dependency tracking.

## Asset Lifecycle

1. **Create** — Asset gets a UUID identity
2. **Version** — Create versions (v1.0.0, v1.1.0, v2.0.0)
3. **Review** — Version submitted for review
4. **Approve** — Version approved for use in scenes
5. **Deprecate** — Version marked as deprecated

## Versioning Rules

- Patch (v1.0.0 → v1.0.1): Metadata fixes, preview updates
- Minor (v1.0.0 → v1.1.0): New poses, expressions, backward-compatible
- Major (v1.0.0 → v2.0.0): Breaking visual changes

## Dependency Graph

When an asset version changes, the dependency graph identifies all affected scenes for incremental re-rendering.

## Where it lives

- Registry and version rules: `src/pvse/domain/registry/` (`asset_registry.py` and related modules), persisted through `src/pvse/storage/repositories/asset_repository.py` and `asset_version_repository.py`.
- HTTP routes: `POST /api/v1/assets`, `GET /api/v1/assets/{asset_id}`, `POST /api/v1/assets/{asset_id}/versions` (list, create and version assets).
- Asset versions referenced in VSDL documents use the `v` prefix (`v1.0.0`); `tests/schemas/test_vsdl_corpus.py` covers the schema contract and ADR 0002 records the immutable-version decision.