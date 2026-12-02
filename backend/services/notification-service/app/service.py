from __future__ import annotations

import logging

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Notification, ProcessedEvent
from app.schemas import NotificationOut, NotificationPage
from app.templates import TEMPLATES
from suraksha_common.errors import NotFoundError
from suraksha_common.events import Event
from suraksha_common.security import Principal

logger = logging.getLogger(__name__)


class NotificationService:
    def handle_event(self, event: Event, session: Session) -> None:
        template = TEMPLATES.get(event.event_type)
        user_id = event.data.get("user_id")
        if template is None or not user_id:
            return
        if session.get(ProcessedEvent, event.event_id) is not None:
            return
        session.add(ProcessedEvent(event_id=event.event_id))
        title, body = template(event.data)
        session.add(
            Notification(user_id=user_id, event_type=event.event_type, title=title, body=body)
        )
        # Mock outbound email/SMS: log only, no PII beyond user_id (docs/open-questions.md Q3).
        logger.info(
            "mock email dispatched",
            extra={"channel": "EMAIL_MOCK", "user_id": user_id, "event_type": event.event_type},
        )

    def mine(
        self, session: Session, principal: Principal, limit: int, offset: int
    ) -> NotificationPage:
        base = select(Notification).where(Notification.user_id == principal.user_id)
        total = session.scalar(select(func.count()).select_from(base.subquery())) or 0
        unread = (
            session.scalar(
                select(func.count()).select_from(
                    base.where(Notification.is_read.is_(False)).subquery()
                )
            )
            or 0
        )
        rows = session.scalars(
            base.order_by(Notification.created_at.desc()).limit(limit).offset(offset)
        ).all()
        return NotificationPage(
            items=[NotificationOut.model_validate(n) for n in rows], total=total, unread=unread
        )

    def mark_read(
        self, session: Session, principal: Principal, notification_id: str
    ) -> NotificationOut:
        item = session.get(Notification, notification_id)
        if item is None or item.user_id != principal.user_id:
            raise NotFoundError("Notification not found")
        item.is_read = True
        session.commit()
        return NotificationOut.model_validate(item)
