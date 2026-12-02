from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

PLATFORMS = Literal[
    "facebook",
    "instagram",
    "tiktok",
    "youtube",
    "threads",
    "linkedin",
    "x",
    "pinterest",
    "website",
    "email",
]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class OrgInput(Input):
    name: str = Field(min_length=2, max_length=160)
    seed_tng_brands: bool = False


class MemberInput(Input):
    user_id: int = Field(gt=0)
    role: Literal["editor", "reviewer", "viewer"]


class BrandInput(Input):
    name: str = Field(min_length=2, max_length=160)
    voice: str = Field(default="Clear, welcoming and factual", max_length=2000)
    audience: str = Field(default="", max_length=600)
    market: str = Field(default="", max_length=160)
    website: str = Field(default="", max_length=500)
    color: str = Field(default="#ed2546", pattern=r"^#[0-9a-fA-F]{6}$")

    @field_validator("website")
    @classmethod
    def website_url(cls, value):
        if value:
            from urllib.parse import urlsplit

            u = urlsplit(value)
            if u.scheme != "https" or not u.hostname or u.username or u.password:
                raise ValueError(
                    "Use a public HTTPS website address without credentials"
                )
        return value


class ContentInput(Input):
    brand_id: str = Field(min_length=1, max_length=32)
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=12000)
    platform: PLATFORMS
    audience: str = Field(default="", max_length=600)
    objective: str = Field(default="", max_length=300)
    keyword: str = Field(default="", max_length=200)
    cta: str = Field(default="", max_length=300)


class ContentEdit(ContentInput):
    version: int = Field(gt=0)


class VersionInput(Input):
    version: int = Field(gt=0)


class ReviewInput(VersionInput):
    decision: Literal["approve", "reject"]


class ScheduleInput(VersionInput):
    scheduled_at: datetime

    @field_validator("scheduled_at")
    @classmethod
    def aware(cls, value):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Include a timezone offset")
        return value


class GenerateInput(Input):
    brand_id: str = Field(min_length=1, max_length=32)
    brief: str = Field(min_length=10, max_length=4000)
    platform: PLATFORMS
    public_facts_confirmed: Literal[True]
    use_ai: bool = False


class KeywordInput(Input):
    brand_id: str = Field(min_length=1, max_length=32)
    phrase: str = Field(min_length=2, max_length=200)


class CampaignInput(Input):
    brand_id: str = Field(min_length=1, max_length=32)
    name: str = Field(min_length=2, max_length=160)
    objective: str = Field(min_length=5, max_length=600)


class SettingsInput(Input):
    mode: Literal["manual", "assisted"]
    paused: bool
    ai_limit: int = Field(ge=0, le=500)
