# ADR 0005: Remotion as Primary Compositor

## Status
Accepted

## Context
We need a video composition engine that supports React-based graphics, timeline animation, and programmatic rendering.

## Decision
Use Remotion as the primary video composition engine. SVG for vector assets, Rive for character rigs, FFmpeg for encoding. Other renderers (Blender, Manim) can be added as adapters later.

## Consequences
- **Positive**: React developer familiarity; timeline-based composition; excellent documentation; active community.
- **Negative**: Chromium-based rendering limits; not ideal for complex 3D; Node.js dependency.

## Related
- ADR 0001: VSDL Renderer Independence
- ADR 0003: Sandboxed Rendering