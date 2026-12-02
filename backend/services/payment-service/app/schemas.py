from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Method = Literal["UPI", "CARD", "NETBANKING"]


class PaymentIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    policy_id: str = Field(min_length=1, max_length=36)
    method: Method
    simulate_failure: bool = False


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    policy_id: str
    user_id: str
    amount: Decimal
    method: Method
    status: Literal["SUCCESS", "FAILED"]
    failure_reason: str | None
    gateway_reference: str
    created_at: datetime


class PaymentPage(BaseModel):
    items: list[PaymentOut]
    total: int
