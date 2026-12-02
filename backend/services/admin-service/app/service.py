from __future__ import annotations

from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import AuditEvent
from app.schemas import AuditEventOut, AuditPage, Dashboard
from suraksha_common.events import Event
from suraksha_common.money import to_money

SUBSCRIBED_EVENTS = (
    "user.registered",
    "catalog.plan.changed",
    "policy.created",
    "policy.issued",
    "policy.cancelled",
    "payment.completed",
    "payment.failed",
)


class AdminService:
    def record(self, event: Event, session: Session) -> None:
        if session.get(AuditEvent, event.event_id) is not None:
            return
        session.add(
            AuditEvent(
                event_id=event.event_id,
                event_type=event.event_type,
                producer=event.producer,
                occurred_at=event.occurred_at,
                correlation_id=event.correlation_id,
                payload=event.data,
            )
        )

    def dashboard(self, session: Session) -> Dashboard:
        counts = dict(
            session.execute(
                select(AuditEvent.event_type, func.count()).group_by(AuditEvent.event_type)
            ).all()
        )
        payloads: list[dict[str, Any]] = list(
            session.scalars(
                select(AuditEvent.payload).where(AuditEvent.event_type == "payment.completed")
            ).all()
        )
        collected = sum((Decimal(p["amount"]) for p in payloads), Decimal(0))
        return Dashboard(
            users_registered=counts.get("user.registered", 0),
            policies_created=counts.get("policy.created", 0),
            policies_issued=counts.get("policy.issued", 0),
            policies_cancelled=counts.get("policy.cancelled", 0),
            payments_completed=counts.get("payment.completed", 0),
            payments_failed=counts.get("payment.failed", 0),
            premium_collected=to_money(collected),
            last_event_at=session.scalar(select(func.max(AuditEvent.occurred_at))),
        )

    def audit(self, session: Session, event_type: str | None, limit: int, offset: int) -> AuditPage:
        query = select(AuditEvent)
        if event_type:
            query = query.where(AuditEvent.event_type == event_type)
        total = session.scalar(select(func.count()).select_from(query.subquery())) or 0
        rows = session.scalars(
            query.order_by(AuditEvent.occurred_at.desc()).limit(limit).offset(offset)
        ).all()
        return AuditPage(items=[AuditEventOut.model_validate(r) for r in rows], total=total)
