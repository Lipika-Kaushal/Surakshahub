from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict


class Dashboard(BaseModel):
    users_registered: int
    policies_created: int
    policies_issued: int
    policies_cancelled: int
    payments_completed: int
    payments_failed: int
    premium_collected: Decimal
    last_event_at: datetime | None


class AuditEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    event_id: str
    event_type: str
    producer: str
    occurred_at: datetime
    correlation_id: str | None
    payload: dict[str, Any]


class AuditPage(BaseModel):
    items: list[AuditEventOut]
    total: int
