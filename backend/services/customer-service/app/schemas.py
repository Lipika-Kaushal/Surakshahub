from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from suraksha_common.clock import utcnow

Relationship = Literal["SPOUSE", "CHILD", "PARENT", "SIBLING", "OTHER"]


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=2, max_length=120)
    phone: str = Field(pattern=r"^\+?[0-9]{10,15}$")
    date_of_birth: date | None = None
    city: str | None = Field(default=None, max_length=80)
    smoker: bool = False

    @field_validator("date_of_birth")
    @classmethod
    def _adult(cls, value: date | None) -> date | None:
        if value is None:
            return value
        today = utcnow().date()
        age = today.year - value.year - ((today.month, today.day) < (value.month, value.day))
        if not 18 <= age <= 100:
            raise ValueError("customer must be between 18 and 100 years old")
        return value


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: str
    email: str
    full_name: str
    phone: str
    date_of_birth: date | None
    city: str | None
    smoker: bool
    created_at: datetime
    updated_at: datetime


class ProfilePage(BaseModel):
    items: list[ProfileOut]
    total: int


class NomineeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=120)
    relationship: Relationship
    share_percent: int = Field(ge=1, le=100)


class NomineeOut(NomineeIn):
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    id: str
