"""Data models for the production pipeline (idea -> script -> VSDL -> MP4)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from pvse import languages
from pvse.production import video_settings, vector_styles

Aspect = Literal["16:9", "9:16", "1:1"]
StyleName = Literal["cinematic", "documentary", "minimal", "ad"]
SceneKind = Literal["any", "opening", "data", "climax", "explainer", "ending"]


class SceneStyleRule(BaseModel):
    style: str
    scene_kind: SceneKind = "any"
    keywords: list[str] = Field(default_factory=list, max_length=12)

    @field_validator("style")
    @classmethod
    def _known_style(cls, value: str) -> str:
        if not vector_styles.is_vector_style(value):
            raise ValueError(f"Unknown vector style preset: {value}")
        return value

    @field_validator("keywords")
    @classmethod
    def _clean_keywords(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        for word in value:
            label = str(word).strip().lower()
            if label and len(label) <= 60 and label not in cleaned:
                cleaned.append(label)
        return cleaned


class ProductionRequest(BaseModel):
    idea: str = Field(min_length=3, max_length=4000)
    duration_seconds: int = Field(default=20, ge=8, le=180)
    aspect: Aspect = "16:9"
    style: StyleName = "cinematic"
    styles: list[str] = Field(default_factory=list, max_length=len(vector_styles.VECTOR_STYLE_IDS))
    style_rules: list[SceneStyleRule] = Field(default_factory=list, max_length=len(vector_styles.VECTOR_STYLE_IDS))
    title: str | None = Field(default=None, max_length=120)
    resolution: str | None = Field(default=None, max_length=16)
    width: int | None = Field(default=None, ge=video_settings.MIN_SIDE, le=video_settings.MAX_SIDE)
    height: int | None = Field(default=None, ge=video_settings.MIN_SIDE, le=video_settings.MAX_SIDE)
    language: str = Field(default="en", max_length=35)

    @field_validator("language")
    @classmethod
    def _known_language(cls, value: str) -> str:
        return languages.normalise_code(value)

    @field_validator("styles")
    @classmethod
    def _known_styles(cls, value: list[str]) -> list[str]:
        picked: list[str] = []
        for style in value:
            if not vector_styles.is_vector_style(style):
                raise ValueError(f"Unknown vector style preset: {style}")
            if style not in picked:
                picked.append(style)
        return picked

    @model_validator(mode="after")
    def _valid_resolution(self) -> "ProductionRequest":
        video_settings.validate_resolution_choice(self.resolution, self.width, self.height)
        for rule in self.style_rules:
            if self.styles and rule.style not in self.styles:
                raise ValueError(f"Scene rule style {rule.style} is not one of the selected styles.")
            if not self.styles:
                raise ValueError("Select at least one vector style before adding scene rules.")
        return self


class SceneSpec(BaseModel):
    index: int
    title: str
    on_screen_text: str
    narration: str
    duration_seconds: float
    motif: str = "rings"
    style: str | None = None
    preview_ready: bool = False
    language: str = "en"


class Script(BaseModel):
    title: str
    logline: str
    scenes: list[SceneSpec]
