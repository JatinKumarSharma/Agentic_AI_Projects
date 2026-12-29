"""Video output resolution preference stored in the user settings file."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from pvse import paths

DEFAULT_PRESET = "1080p"
CUSTOM_PRESET = "custom"
MIN_SIDE = 240
MAX_SIDE = 4320

PRESET_SIZES: dict[str, tuple[int, int]] = {
    "480p": (854, 480),
    "720p": (1280, 720),
    "1080p": (1920, 1080),
    "1440p": (2560, 1440),
    "2160p": (3840, 2160),
}

PRESET_LABELS: dict[str, str] = {
    "480p": "480p (SD)",
    "720p": "720p (HD)",
    "1080p": "1080p (Full HD)",
    "1440p": "1440p (QHD)",
    "2160p": "2160p (4K)",
}


class VideoSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    preset: str = Field(default=DEFAULT_PRESET)
    width: int = Field(default=1920, ge=MIN_SIDE, le=MAX_SIDE)
    height: int = Field(default=1080, ge=MIN_SIDE, le=MAX_SIDE)

    @field_validator("preset")
    @classmethod
    def _known_preset(cls, value: str) -> str:
        if value != CUSTOM_PRESET and value not in PRESET_SIZES:
            allowed = ", ".join([*PRESET_SIZES, CUSTOM_PRESET])
            raise ValueError(f"Resolution preset must be one of: {allowed}")
        return value

    @model_validator(mode="after")
    def _derive_dimensions(self) -> "VideoSettings":
        if self.preset != CUSTOM_PRESET:
            width, height = PRESET_SIZES[self.preset]
            self.width = width
            self.height = height
        elif self.width % 2 or self.height % 2:
            raise ValueError("Custom resolution width and height must be even numbers")
        return self


def _error_text(exc: ValidationError) -> str:
    errors = exc.errors()
    if errors:
        message = str(errors[0].get("msg") or exc)
        return message.removeprefix("Value error, ")
    return str(exc)


def read_video_settings() -> VideoSettings:
    raw = paths.read_settings().get("video")
    if not isinstance(raw, dict):
        return VideoSettings()
    try:
        return VideoSettings.model_validate(raw)
    except ValidationError:
        return VideoSettings()


def save_video_settings(
    preset: str,
    width: int | None = None,
    height: int | None = None,
) -> VideoSettings:
    if preset == CUSTOM_PRESET:
        if width is None or height is None:
            raise ValueError("Custom resolution needs both width and height")
        payload: dict[str, Any] = {"preset": preset, "width": width, "height": height}
    else:
        payload = {"preset": preset}
    try:
        model = VideoSettings.model_validate(payload)
    except ValidationError as exc:
        raise ValueError(_error_text(exc)) from exc
    settings = paths.read_settings()
    settings["video"] = model.model_dump()
    paths.write_settings(settings)
    return model


def validate_resolution_choice(
    preset: str | None,
    width: int | None = None,
    height: int | None = None,
) -> str | None:
    """Validate a per-video resolution override; returns the normalized preset or None."""
    if preset is None or not str(preset).strip():
        return None
    choice = str(preset).strip()
    if choice == CUSTOM_PRESET:
        if width is None or height is None:
            raise ValueError("Custom resolution needs both width and height")
        save_payload = {"preset": choice, "width": width, "height": height}
        try:
            VideoSettings.model_validate(save_payload)
        except ValidationError as exc:
            raise ValueError(_error_text(exc)) from exc
        return choice
    if choice not in PRESET_SIZES:
        allowed = ", ".join([*PRESET_SIZES, CUSTOM_PRESET])
        raise ValueError(f"Resolution preset must be one of: {allowed}")
    return choice


def dimensions_for(aspect: str, settings: VideoSettings | None = None) -> tuple[int, int]:
    active = settings or read_video_settings()
    base_width, base_height = active.width, active.height
    try:
        ratio_w, ratio_h = (int(part) for part in str(aspect).split(":", 1))
    except ValueError:
        return base_width, base_height
    if ratio_w <= 0 or ratio_h <= 0:
        return base_width, base_height
    if ratio_w == ratio_h:
        side = min(base_width, base_height)
        return side, side
    if ratio_w < ratio_h:
        return base_height, base_width
    return base_width, base_height


def resolve_dimensions(
    aspect: str,
    preset: str | None = None,
    width: int | None = None,
    height: int | None = None,
) -> tuple[int, int]:
    choice = validate_resolution_choice(preset, width, height)
    if choice is None:
        return dimensions_for(aspect)
    if choice == CUSTOM_PRESET:
        base = VideoSettings.model_validate({"preset": choice, "width": width, "height": height})
    else:
        base = VideoSettings(preset=choice)
    return dimensions_for(aspect, base)


def settings_payload() -> dict[str, Any]:
    active = read_video_settings()
    return {
        "preset": active.preset,
        "width": active.width,
        "height": active.height,
        "presets": [
            {"id": preset, "label": PRESET_LABELS[preset], "width": width, "height": height}
            for preset, (width, height) in PRESET_SIZES.items()
        ],
        "custom": {"min": MIN_SIDE, "max": MAX_SIDE, "step": 2},
        "aspects": {
            aspect: {
                "width": dimensions_for(aspect, active)[0],
                "height": dimensions_for(aspect, active)[1],
            }
            for aspect in ("16:9", "9:16", "1:1")
        },
    }
