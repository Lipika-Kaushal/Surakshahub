from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

PolicyStatus = Literal["PENDING_PAYMENT", "ACTIVE", "CANCELLED"]


class PolicyCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    quote_id: str = Field(min_length=1, max_length=36)


class PolicyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    policy_number: str | None
    user_id: str
    quote_id: str
    product_id: str
    product_name: str
    category: str
    sum_insured: Decimal
    term_years: int
    premium_amount: Decimal
    status: PolicyStatus
    start_date: date | None
    end_date: date | None
    created_at: datetime
    updated_at: datetime


class PolicyPage(BaseModel):
    items: list[PolicyOut]
    total: int
