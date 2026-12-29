"""Renderer selection algorithm.

Selects the best renderer adapter for a given scene and profile based on
capabilities, supported features, and unsupported feature count.
"""

from typing import Any, Dict, List, Tuple

from pvse.renderer.interface import RenderProfile, RendererAdapter

MINIMUM_ACCEPTABLE_SCORE = 0.0


def select_renderer(
    scene_doc: Dict[str, Any],
    profile: RenderProfile,
    available_adapters: List[RendererAdapter],
) -> Tuple[RendererAdapter, List[str]]:
    """Select the best renderer for a scene and profile.

    Returns (best_adapter, warnings) where warnings lists unsupported
    features the chosen renderer will approximate.
    """
    candidates = []

    for adapter in available_adapters:
        if profile.name not in adapter.supported_profiles:
            continue

        unsupported = adapter.validate(scene_doc)
        score = _score_adapter(adapter, scene_doc, profile, unsupported)
        candidates.append((score, adapter, unsupported))

    if not candidates:
        raise ValueError(
            f"No renderer supports profile '{profile.name}' for this scene"
        )

    candidates.sort(key=lambda x: x[0], reverse=True)
    best_score, best_adapter, warnings = candidates[0]

    if best_score < MINIMUM_ACCEPTABLE_SCORE:
        raise ValueError(
            f"Best renderer score {best_score} below minimum acceptable"
        )

    return best_adapter, warnings


def _score_adapter(
    adapter: RendererAdapter,
    scene_doc: Dict[str, Any],
    profile: RenderProfile,
    unsupported: List[str],
) -> float:
    """Score a renderer adapter for a given scene/profile."""
    score = 0.0

    # Base score for supporting the profile
    score += 10.0

    # Penalty for unsupported features
    score -= len(unsupported) * 5.0

    # Bonus for CPU-only rendering (important for Phase 0)
    caps = adapter.capabilities
    if caps.get("cpu_only"):
        score += 5.0

    # Bonus for vector support
    if caps.get("supports_vector"):
        score += 3.0

    # Bonus for camera movement
    if caps.get("supports_camera_movement"):
        score += 2.0

    # Resolution capability bonus
    max_res = caps.get("max_resolution", {})
    max_width = max_res.get("width", 0)
    if max_width >= profile.width:
        score += 2.0

    return score


__all__ = ["select_renderer", "MINIMUM_ACCEPTABLE_SCORE"]