# ADR 0003: Sandboxed Rendering

## Status
Accepted

## Context
Render workers execute user-influenced code (Remotion bundles compiled from VSDL). We need isolation from the host system.

## Decision
Run render workers in isolated containers with cgroups v2 resource limits, no network access, read-only asset mounts, and tmpfs output directories.

## Consequences
- **Positive**: Security (no host escape); resource isolation; reproducible builds.
- **Negative**: Container startup overhead; operational complexity.

## Related
- ADR 0001: VSDL Renderer Independence
- ADR 0005: Remotion as Primary Compositor