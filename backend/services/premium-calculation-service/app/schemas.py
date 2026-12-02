from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Rider = Literal["CRITICAL_ILLNESS", "ACCIDENTAL_DEATH"]


class QuoteIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_id: str = Field(min_length=1, max_length=36)
    age: int = Field(ge=0, le=100)
    sum_insured: Decimal = Field(gt=0, le=Decimal("1000000000"), decimal_places=2)
    term_years: int = Field(ge=1, le=40)
    smoker: bool = False
    riders: list[Rider] = Field(default_factory=list, max_length=2)

    @field_validator("riders")
    @classmethod
    def _unique(cls, value: list[Rider]) -> list[Rider]:
        if len(set(value)) != len(value):
            raise ValueError("riders must be unique")
        return value


class QuoteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    product_id: str
    product_name: str
    category: str
    user_id: str | None
    age: int
    sum_insured: Decimal
    term_years: int
    smoker: bool
    riders: list[str]
    base_premium: Decimal
    age_loading: Decimal
    smoker_loading: Decimal
    rider_premium: Decimal
    annual_premium: Decimal
    gst: Decimal
    total_payable: Decimal
    created_at: datetime
    valid_until: datetime
