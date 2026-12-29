# ADR 0001: VSDL Renderer Independence

## Status
Accepted

## Context
We need a scene description format that is not coupled to any specific rendering engine (Remotion, Blender, Manim, etc.). Allowing AI to generate arbitrary render code would create inconsistency, breakage, and security risks.

## Decision
Create a renderer-independent Visual Scene Description Language (VSDL) as a JSON Schema. AI generates VSDL documents; deterministic renderers compile VSDL to their native format. The VSDL is the single source of truth for scene composition.

## Consequences
- **Positive**: Renderer swap without changing creative layer; deterministic output; security (no arbitrary code execution); testability.
- **Negative**: VSDL must be carefully designed to support all visual methods; compilation layer adds complexity.

## Related
- ADR 0002: Immutable Asset Versions
- ADR 0005: Remotion as Primary Compositor