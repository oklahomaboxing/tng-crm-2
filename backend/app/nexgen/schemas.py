from decimal import Decimal
from typing import Literal
from urllib.parse import urlsplit, parse_qsl
from pydantic import BaseModel, Field, ConfigDict, field_validator

STOREFRONT = "https://nexgen.herbalife.com/en-us/u"


def storefront_url(value):
    if not value:
        return value
    parsed = urlsplit(value)
    if (
        parsed.scheme != "https"
        or parsed.hostname != "nexgen.herbalife.com"
        or parsed.port not in (None, 443)
        or parsed.username
        or parsed.password
        or parsed.fragment
    ):
        raise ValueError(
            "Use an official NexGen HTTPS storefront link without credentials or fragments"
        )
    if any(any(word in key.lower() for word in ('token', 'secret', 'session', 'password', 'credential', 'auth', 'signature', 'api_key')) for key, _ in parse_qsl(parsed.query)):
        raise ValueError('Do not store credential-bearing or signed session links in the public catalog')
    return value


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ProductInput(Input):
    sku: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=2, max_length=180)
    flavor: str = Field(min_length=1, max_length=100)
    family: str = Field(min_length=1, max_length=100)
    ingredients: str = Field(min_length=10, max_length=8000)
    allergens: list[str] = Field(max_length=50)
    programs: list[
        Literal["balanced_meals", "training_support", "general_wellness"]
    ] = Field(min_length=1, max_length=3)
    dietary_tags: list[str] = Field(default=[], max_length=30)
    servings_per_container: Decimal = Field(gt=0, le=1000, decimal_places=3)
    plan_daily_servings: Decimal = Field(gt=0, le=20, decimal_places=3)
    max_daily_servings: Decimal = Field(gt=0, le=20, decimal_places=3)
    price_cents: int | None = Field(default=None, ge=0, le=100000)
    source_url: str = Field(max_length=700)
    product_url: str = Field(default="", max_length=700)
    professional_review_evidence: str = Field(min_length=20, max_length=600)
    label_and_price_verified: Literal[True]
    active: bool = True

    @field_validator("source_url", "product_url")
    @classmethod
    def official_url(cls, value):
        return storefront_url(value)

    @field_validator("source_url")
    @classmethod
    def source_required(cls, value):
        if not value:
            raise ValueError("An official source is required")
        return value

    @field_validator("allergens", "dietary_tags")
    @classmethod
    def tags(cls, value):
        if any(not v.strip() or len(v) > 80 for v in value):
            raise ValueError("Use short, nonempty ingredient/allergen tags")
        return sorted({v.strip().lower() for v in value})


class Selection(Input):
    product_id: str = Field(min_length=1, max_length=32)
    daily_servings: Decimal = Field(gt=0, le=20, decimal_places=3)


class ListInput(Input):
    supply_days: Literal[7, 30, 60, 90]
    program: Literal["balanced_meals", "training_support", "general_wellness"]
    dietary_requirements: list[str] = Field(default=[], max_length=20)
    allergens: list[str] = Field(default=[], max_length=30)
    avoid_ingredients: list[str] = Field(default=[], max_length=30)
    selections: list[Selection] = Field(default=[], max_length=20)
    budget_cents: int | None = Field(default=None, ge=0, le=1000000)
    preferred_flavors: list[str] = Field(default=[], max_length=20)
    auto_recommend: bool = True
    allow_substitutions: bool = False
    supplement_free: bool = False
    screening_completed: Literal[True]
    professional_review_required: bool = False
    pregnant_or_nursing: bool = False
    takes_medication: bool = False
    medical_condition: bool = False
    reminder_opt_in: bool = False
    use_ai: bool = False

    @field_validator(
        "dietary_requirements", "allergens", "avoid_ingredients", "preferred_flavors"
    )
    @classmethod
    def tags(cls, value):
        if any(not v.strip() or len(v) > 80 for v in value):
            raise ValueError("Use short, nonempty screening tags")
        return sorted({v.strip().lower() for v in value})


class ApproveInput(Input):
    reviewed: Literal[True]
    disclosure_acknowledged: Literal[True]
    screening_still_current: Literal[True]


class ReminderInput(Input):
    opt_in: bool
