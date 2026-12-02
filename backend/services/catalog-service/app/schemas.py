from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

Category = Literal["HEALTH", "LIFE", "MOTOR", "TRAVEL"]


class ProductIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(pattern=r"^[A-Z0-9-]{3,20}$")
    name: str = Field(min_length=3, max_length=120)
    category: Category
    insurer_name: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=2000)
    base_rate_per_thousand: Decimal = Field(gt=0, max_digits=10, decimal_places=4)
    min_sum_insured: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    max_sum_insured: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    min_age: int = Field(ge=0, le=100)
    max_age: int = Field(ge=0, le=100)
    allowed_terms: list[int] = Field(min_length=1, max_length=20)
    features: list[str] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def _ranges(self) -> Self:
        if self.min_sum_insured > self.max_sum_insured:
            raise ValueError("min_sum_insured must be <= max_sum_insured")
        if self.min_age > self.max_age:
            raise ValueError("min_age must be <= max_age")
        if any(t < 1 or t > 40 for t in self.allowed_terms):
            raise ValueError("allowed_terms must be between 1 and 40 years")
        if any(len(f) > 200 for f in self.features):
            raise ValueError("feature text too long")
        self.allowed_terms = sorted(set(self.allowed_terms))
        return self


class ProductUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=3, max_length=120)
    insurer_name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    base_rate_per_thousand: Decimal | None = Field(default=None, gt=0, decimal_places=4)
    min_sum_insured: Decimal | None = Field(default=None, gt=0, decimal_places=2)
    max_sum_insured: Decimal | None = Field(default=None, gt=0, decimal_places=2)
    min_age: int | None = Field(default=None, ge=0, le=100)
    max_age: int | None = Field(default=None, ge=0, le=100)
    allowed_terms: list[int] | None = Field(default=None, min_length=1, max_length=20)
    features: list[str] | None = Field(default=None, max_length=20)
    is_active: bool | None = None


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    code: str
    name: str
    category: Category
    insurer_name: str
    description: str
    base_rate_per_thousand: Decimal
    min_sum_insured: Decimal
    max_sum_insured: Decimal
    min_age: int
    max_age: int
    allowed_terms: list[int]
    features: list[str]
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ProductPage(BaseModel):
    items: list[ProductOut]
    total: int
