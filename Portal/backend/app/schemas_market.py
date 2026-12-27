"""Validated contracts for the Artilus market (booth rental, artwork sales) and remix publishing."""
from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator

_DATA_URL = re.compile(r"^data:(?P<mime>[a-z0-9.+/-]+);base64,(?P<data>[A-Za-z0-9+/=\s]+)$")


def _validate_data_url(value: str | None) -> str | None:
    if value is None:
        return None
    match = _DATA_URL.fullmatch(value)
    if not match:
        raise ValueError("asset must be a base64 data URL")
    return value


class RegisterRequest(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    name: str = Field(min_length=1, max_length=40)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def email_shape(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[A-Za-z]{2,}", value):
            raise ValueError("invalid email address")
        return value

    @field_validator("name")
    @classmethod
    def name_shape(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("name cannot be empty")
        return value


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def email_lower(cls, value: str) -> str:
        return value.strip().lower()


class InstallationCreate(BaseModel):
    slot_id: str = Field(pattern=r"^booth-[0-9]{2}$")
    title: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=1200)
    price_cents: int = Field(ge=1, le=100_000_000)
    days: int = Field(ge=1, le=90)
    image: str = Field(max_length=9_000_000)
    width_cm: float | None = Field(default=None, gt=0, le=2000)
    height_cm: float | None = Field(default=None, gt=0, le=2000)

    @field_validator("title", "description")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("image")
    @classmethod
    def image_data_url(cls, value: str) -> str:
        checked = _validate_data_url(value)
        assert checked is not None
        return checked


class OrderCreate(BaseModel):
    installation_id: str = Field(pattern=r"^[a-f0-9]{32}$")
    shipping_name: str = Field(min_length=1, max_length=60)
    shipping_phone: str = Field(default="", max_length=40)
    shipping_address: str = Field(min_length=5, max_length=300)

    @field_validator("shipping_name", "shipping_phone", "shipping_address")
    @classmethod
    def strip_shipping(cls, value: str) -> str:
        return value.strip()


class ShipRequest(BaseModel):
    carrier: str = Field(min_length=1, max_length=40)
    tracking_no: str = Field(min_length=1, max_length=80)

    @field_validator("carrier", "tracking_no")
    @classmethod
    def strip_ship(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("cannot be empty")
        return value


class DerivativeCreate(BaseModel):
    artwork_id: str = Field(default="custom", pattern=r"^[a-z0-9-]{2,48}$")
    kind: Literal["model3d", "short_video", "merch"]
    title: str = Field(min_length=1, max_length=120)
    caption: str = Field(default="", max_length=2000)
    hashtags: list[str] = Field(default_factory=list, max_length=12)
    style: str = Field(default="", max_length=48)
    platform: str = Field(default="", max_length=24)
    agency: Literal["algorithmic-local", "live-multimodal"] = "algorithmic-local"
    asset_mime: str | None = Field(default=None, max_length=64)
    asset: str | None = Field(default=None, max_length=17_000_000)

    @field_validator("title", "caption", "style", "platform")
    @classmethod
    def strip_fields(cls, value: str) -> str:
        return value.strip()

    @field_validator("hashtags")
    @classmethod
    def clean_hashtags(cls, value: list[str]) -> list[str]:
        cleaned = []
        for tag in value:
            tag = tag.strip()[:40]
            if tag:
                cleaned.append(tag if tag.startswith("#") else f"#{tag}")
        return cleaned

    @field_validator("asset")
    @classmethod
    def asset_data_url(cls, value: str | None) -> str | None:
        return _validate_data_url(value)


class PublicationCreate(BaseModel):
    platform: str = Field(pattern=r"^[a-z0-9-]{2,24}$")
    action: Literal["prepared", "copied", "shared", "opened", "exported"] = "prepared"
    url: str | None = Field(default=None, max_length=500)
