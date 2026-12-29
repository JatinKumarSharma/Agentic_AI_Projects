"""Publishing platform profiles and per-platform recommendations.

When a user starts a run they are asked where the video is going (one platform
or all of them).  The agent then advises on aspect ratio, length and the first
three seconds, and only applies that advice when the user accepts it.
"""

from __future__ import annotations

from typing import Any

PLATFORMS: dict[str, dict[str, Any]] = {
    "all": {
        "label": "All platforms",
        "description": "One cut that works everywhere; vertical crops can be made later.",
        "aspect": None,
        "min_duration": 0,
        "max_duration": 60,
        "hook": "Open in the first 3 seconds with the single most interesting claim or question, before any logo or setup.",
        "tips": [
            "Keep on-screen text short so the video still works muted",
            "End with one clear takeaway line",
            "Post the wide cut on long-form sites and a vertical crop on short-form apps",
        ],
    },
    "youtube": {
        "label": "YouTube",
        "description": "Long-form landscape video with a title and thumbnail.",
        "aspect": "16:9",
        "min_duration": 30,
        "max_duration": 600,
        "hook": "Open with the payoff or the big question in the first 3 seconds, then move into the setup; skip long intros and logos.",
        "tips": [
            "Give the video a specific, searchable title",
            "Plan a strong thumbnail moment",
            "Pace beats every 20-40 seconds so viewers stay",
        ],
    },
    "youtube_shorts": {
        "label": "YouTube Shorts",
        "description": "Vertical short video under 60 seconds.",
        "aspect": "9:16",
        "min_duration": 15,
        "max_duration": 60,
        "hook": "Start at the most surprising moment with a 3-6 word text hook; no intro, no logo.",
        "tips": ["Keep it under 60 seconds", "Loop the ending back into the first frame"],
    },
    "tiktok": {
        "label": "TikTok",
        "description": "Vertical short video, discovered through the For You feed.",
        "aspect": "9:16",
        "min_duration": 9,
        "max_duration": 60,
        "hook": "Put a 3-6 word text hook on the first frame and land the point within 3 seconds; fast motion beats slow reveals.",
        "tips": [
            "Burn captions in: most viewers watch muted",
            "Keep the title short with 3-4 hashtags",
        ],
    },
    "instagram_reels": {
        "label": "Instagram Reels",
        "description": "Vertical short video for the Reels tab.",
        "aspect": "9:16",
        "min_duration": 9,
        "max_duration": 90,
        "hook": "Lead with a bold visual and a 3-6 word text hook in the first 3 seconds so viewers stop scrolling.",
        "tips": ["Add a short caption with the main takeaway", "Leave safe space at top and bottom for the app UI"],
    },
    "facebook": {
        "label": "Facebook",
        "description": "Feed video on Facebook.",
        "aspect": "1:1",
        "min_duration": 15,
        "max_duration": 120,
        "hook": "State the benefit or question in the first 3 seconds with captions on, because most feed video plays muted.",
        "tips": ["Square video takes more feed space than landscape", "Add a readable caption"],
    },
    "linkedin": {
        "label": "LinkedIn",
        "description": "Professional feed video.",
        "aspect": "16:9",
        "min_duration": 30,
        "max_duration": 180,
        "hook": "Lead with the practical business takeaway in the first 3 seconds, then explain it; keep the tone direct.",
        "tips": ["Open with a one-line text card", "Keep captions burned in for muted autoplay"],
    },
    "x": {
        "label": "X (Twitter)",
        "description": "Short feed video on X.",
        "aspect": "16:9",
        "min_duration": 15,
        "max_duration": 140,
        "hook": "Make one bold claim in the first 3 seconds and prove it in the rest of the clip.",
        "tips": ["Keep it under 2 minutes 20 seconds", "Put the main point in the post text too"],
    },
}

ALIASES = {
    "universal": "all",
    "everywhere": "all",
    "yt": "youtube",
    "youtube_long": "youtube",
    "shorts": "youtube_shorts",
    "youtubeshorts": "youtube_shorts",
    "youtube_short": "youtube_shorts",
    "instagram": "instagram_reels",
    "ig": "instagram_reels",
    "insta": "instagram_reels",
    "reels": "instagram_reels",
    "facebook_reels": "facebook",
    "twitter": "x",
    "x_twitter": "x",
    "twitter_x": "x",
}


def normalize_platform(value: Any) -> str:
    raw = str(value or "all").strip().lower().replace("-", "_").replace(" ", "_")
    raw = ALIASES.get(raw, raw)
    if raw not in PLATFORMS:
        raise ValueError(
            f"Unknown platform {value!r}. Choose one of: {', '.join(PLATFORMS)}"
        )
    return raw


def platform_options() -> list[dict[str, str]]:
    return [
        {"id": pid, "label": profile["label"], "description": profile["description"]}
        for pid, profile in PLATFORMS.items()
    ]


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def recommend(
    platform: Any,
    brief: dict[str, Any] | None = None,
    *,
    min_duration: float = 1.0,
    max_duration: float = 180.0,
    supports_aspect: bool = True,
) -> dict[str, Any]:
    """Advice for publishing a video on ``platform``; never changes the brief."""
    pid = normalize_platform(platform)
    profile = PLATFORMS[pid]
    data = brief or {}
    current_aspect = data.get("aspect") if supports_aspect and data.get("aspect") else None
    raw_duration = data.get("duration_seconds")
    try:
        current_duration = float(raw_duration) if raw_duration is not None else None
    except (TypeError, ValueError):
        current_duration = None

    suggestions: list[dict[str, Any]] = []
    recommended_aspect = profile["aspect"] if supports_aspect else None
    if supports_aspect and recommended_aspect is not None:
        changes = current_aspect != recommended_aspect
        suggestions.append(
            {
                "key": "aspect",
                "label": "Aspect ratio",
                "current": current_aspect,
                "recommended": recommended_aspect,
                "reason": f"{profile['label']} works best at {recommended_aspect}.",
                "changes": changes,
            }
        )
    elif supports_aspect and current_aspect is not None:
        suggestions.append(
            {
                "key": "aspect",
                "label": "Aspect ratio",
                "current": current_aspect,
                "recommended": current_aspect,
                "reason": "No single ratio fits every platform; keep your current ratio and crop vertical clips later.",
                "changes": False,
            }
        )

    line_low = float(min_duration)
    line_high = max(line_low, float(max_duration))
    platform_low = float(profile["min_duration"])
    platform_high = float(profile["max_duration"])
    if current_duration is None:
        target = _clamp(platform_high, line_low, line_high)
        recommended_duration = round(target, 2)
        changes = True
        reason = (
            f"{profile['label']} is best at {profile['min_duration']}-{profile['max_duration']} s; "
            f"use {recommended_duration:g} s."
        )
    elif line_low - 0.05 <= current_duration <= line_high + 0.05:
        recommended_duration = round(current_duration, 2)
        changes = False
        if platform_low - 0.05 <= current_duration <= platform_high + 0.05:
            reason = f"{profile['min_duration']}-{profile['max_duration']} s fits {profile['label']}."
        else:
            reason = (
                f"Keep your {recommended_duration:g} s length: it fits this line's "
                f"{line_low:g}-{line_high:g} s range. {profile['label']} usually suits "
                f"{profile['min_duration']}-{profile['max_duration']} s, and the agent will not "
                "shorten it unless you ask."
            )
    else:
        target = _clamp(current_duration, line_low, line_high)
        recommended_duration = round(target, 2)
        changes = abs(recommended_duration - current_duration) > 0.05
        verb = "shorten" if recommended_duration < current_duration else "lengthen"
        reason = (
            f"This line accepts {line_low:g}-{line_high:g} s; {verb} to {recommended_duration:g} s. "
            f"{profile['label']} usually suits {profile['min_duration']}-{profile['max_duration']} s."
        )
    suggestions.append(
        {
            "key": "duration_seconds",
            "label": "Length",
            "current": current_duration,
            "recommended": recommended_duration,
            "reason": reason,
            "changes": changes,
        }
    )
    suggestions.append(
        {
            "key": "hook",
            "label": "First 3 seconds",
            "current": None,
            "recommended": profile["hook"],
            "reason": "The first 3 seconds decide whether people keep watching.",
            "changes": True,
        }
    )
    return {
        "platform": pid,
        "label": profile["label"],
        "description": profile["description"],
        "current": {"aspect": current_aspect, "duration_seconds": current_duration},
        "recommended": {"aspect": recommended_aspect, "duration_seconds": recommended_duration},
        "suggestions": suggestions,
        "tips": list(profile["tips"]),
        "changes_any": any(row["changes"] for row in suggestions if row["key"] != "hook"),
    }


def apply_choice(
    brief: dict[str, Any],
    *,
    min_duration: float = 1.0,
    max_duration: float = 180.0,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Record the platform answer and apply the advice only when the user accepted it."""
    platform = normalize_platform(brief.get("platform", "all"))
    accept = bool(brief.get("accept_platform_advice", False))
    supports_aspect = "aspect" in brief
    advice = recommend(
        platform,
        brief,
        min_duration=min_duration,
        max_duration=max_duration,
        supports_aspect=supports_aspect,
    )
    answers = dict(brief.get("answers") or {})
    answers["platform"] = platform
    answers["platform_advice"] = "accepted" if accept else "declined"
    if accept:
        recommended = advice["recommended"]
        if supports_aspect and recommended.get("aspect"):
            brief["aspect"] = recommended["aspect"]
        if recommended.get("duration_seconds") is not None:
            brief["duration_seconds"] = recommended["duration_seconds"]
        answers["platform_guidance"] = {
            "platform": advice["label"],
            "aspect": brief.get("aspect"),
            "duration_seconds": brief.get("duration_seconds"),
            "hook": PLATFORMS[platform]["hook"],
            "tips": advice["tips"],
        }
    brief["platform"] = platform
    brief["accept_platform_advice"] = accept
    brief["answers"] = answers
    return brief, advice
