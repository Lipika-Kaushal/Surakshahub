from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import JSON, Boolean, DateTime, Integer, Numeric, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from suraksha_common.clock import utcnow


class Base(DeclarativeBase):
    pass


class Quote(Base):
    __tablename__ = "quotes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    product_id: Mapped[str] = mapped_column(String(36), index=True)
    product_name: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(10))
    user_id: Mapped[str | None] = mapped_column(String(36), index=True, nullable=True)
    age: Mapped[int] = mapped_column(Integer)
    sum_insured: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    term_years: Mapped[int] = mapped_column(Integer)
    smoker: Mapped[bool] = mapped_column(Boolean)
    riders: Mapped[list[str]] = mapped_column(JSON)
    base_premium: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    age_loading: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    smoker_loading: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    rider_premium: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    annual_premium: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    gst: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    total_payable: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    valid_until: Mapped[datetime] = mapped_column(DateTime(timezone=True))
