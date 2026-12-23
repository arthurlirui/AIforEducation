"""Validated Artilus multimodal planning and animation contracts."""
from __future__ import annotations

import math
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ScenePlanRequest(_StrictModel):
    """A curated artwork or an inline image; inline images take precedence.

    ``painting`` remains defaulted for compatibility with the Artilus local proxy.
    """

    painting: str = Field(default="starry-night", pattern=r"^[a-z0-9-]{2,48}$")
    image: str | None = Field(default=None, max_length=12_000_000)
    intent: str = Field(default="", max_length=1200)
    generate_glb: bool = False

    @field_validator("image")
    @classmethod
    def image_is_data_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if value.startswith(("data:image/png;base64,", "data:image/jpeg;base64,")):
            return value
        raise ValueError("image must be a PNG/JPEG base64 data URL")


class SceneLayer(_StrictModel):
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]{0,47}$")
    name: str = Field(min_length=1, max_length=80)
    role: Literal["foreground", "midground", "background", "sky"]
    kind: Literal["landscape", "architecture", "tree", "water", "path", "lights", "original"]
    color: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    position: list[float] = Field(min_length=3, max_length=3)
    scale: list[float] = Field(min_length=3, max_length=3)
    rotation: list[float] = Field(default_factory=lambda: [0.0, 0.0, 0.0], min_length=3, max_length=3)

    @field_validator("position", "scale", "rotation")
    @classmethod
    def finite_bounded_vector(cls, value: list[float]) -> list[float]:
        if any(not math.isfinite(v) or abs(v) > 100 for v in value):
            raise ValueError("scene coordinates must be finite and within [-100, 100]")
        return value

    @field_validator("scale")
    @classmethod
    def positive_scale(cls, value: list[float]) -> list[float]:
        if any(v <= 0.02 for v in value):
            raise ValueError("scene element dimensions must be positive")
        return value


class SceneSpec(_StrictModel):
    title: str = Field(min_length=1, max_length=100)
    summary: str = Field(min_length=1, max_length=1600)
    palette: list[str] = Field(min_length=3, max_length=8)
    layers: list["SceneLayer"] = Field(min_length=3, max_length=32)
    camera_moves: list[str] = Field(min_length=3, max_length=6)
    narration: str = Field(default="", max_length=1600)

    @field_validator("palette")
    @classmethod
    def colors_are_hex(cls, value: list[str]) -> list[str]:
        import re

        if any(not re.fullmatch(r"#[0-9a-fA-F]{6}", color) for color in value):
            raise ValueError("palette must contain six-digit hex colors")
        return [color.upper() for color in value]

    @field_validator("camera_moves")
    @classmethod
    def camera_moves_are_nonempty(cls, value: list[str]) -> list[str]:
        if any(not move.strip() or len(move) > 240 for move in value):
            raise ValueError("camera moves must be nonempty and at most 240 characters")
        return value

    @model_validator(mode="after")
    def layer_ids_are_unique(self) -> "SceneSpec":
        ids = [layer.id for layer in self.layers]
        if len(set(ids)) != len(ids):
            raise ValueError("layer ids must be unique")
        return self


class ScenePlanResponse(_StrictModel):
    plan_id: str
    source: Literal["multimodal-live"]
    provider: str
    spec: SceneSpec
    artifacts: dict[str, Any] = Field(default_factory=dict)


class AnimationRequest(_StrictModel):
    scene_id: Literal["starry-night"]
    route: Literal["wan", "ltx", "render-only"]
