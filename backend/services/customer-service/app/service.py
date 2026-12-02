from __future__ import annotations

import logging

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Nominee, Profile
from app.schemas import NomineeIn, NomineeOut, ProfileOut, ProfilePage, ProfileUpdate
from suraksha_common.errors import BusinessRuleError, NotFoundError
from suraksha_common.events import Event
from suraksha_common.security import Principal

logger = logging.getLogger(__name__)
MAX_NOMINEES = 5


class CustomerService:
    def _get_or_create(self, session: Session, principal: Principal) -> Profile:
        profile = session.get(Profile, principal.user_id)
        if profile is None:
            profile = Profile(user_id=principal.user_id, email=principal.email or "")
            session.add(profile)
            session.commit()
        return profile

    def get_profile(self, session: Session, principal: Principal) -> ProfileOut:
        return ProfileOut.model_validate(self._get_or_create(session, principal))

    def update_profile(
        self, session: Session, principal: Principal, data: ProfileUpdate
    ) -> ProfileOut:
        profile = self._get_or_create(session, principal)
        for key, value in data.model_dump().items():
            setattr(profile, key, value)
        session.commit()
        return ProfileOut.model_validate(profile)

    def list_profiles(self, session: Session, limit: int, offset: int) -> ProfilePage:
        total = session.scalar(select(func.count()).select_from(Profile)) or 0
        rows = session.scalars(
            select(Profile).order_by(Profile.created_at.desc()).limit(limit).offset(offset)
        ).all()
        return ProfilePage(items=[ProfileOut.model_validate(p) for p in rows], total=total)

    def list_nominees(self, session: Session, principal: Principal) -> list[NomineeOut]:
        rows = session.scalars(select(Nominee).where(Nominee.user_id == principal.user_id)).all()
        return [NomineeOut.model_validate(n) for n in rows]

    def add_nominee(self, session: Session, principal: Principal, data: NomineeIn) -> NomineeOut:
        self._get_or_create(session, principal)
        existing = self.list_nominees(session, principal)
        if len(existing) >= MAX_NOMINEES:
            raise BusinessRuleError("NOMINEE_LIMIT", f"At most {MAX_NOMINEES} nominees allowed")
        if sum(n.share_percent for n in existing) + data.share_percent > 100:
            raise BusinessRuleError("NOMINEE_SHARE_EXCEEDED", "Nominee shares exceed 100%")
        nominee = Nominee(user_id=principal.user_id, **data.model_dump())
        session.add(nominee)
        session.commit()
        return NomineeOut.model_validate(nominee)

    def delete_nominee(self, session: Session, principal: Principal, nominee_id: str) -> None:
        nominee = session.get(Nominee, nominee_id)
        if nominee is None or nominee.user_id != principal.user_id:
            raise NotFoundError("Nominee not found")
        session.delete(nominee)
        session.commit()

    def on_user_registered(self, event: Event, session: Session) -> None:
        data = event.data
        if data.get("role") != "CLIENT" or session.get(Profile, data["user_id"]) is not None:
            return
        session.add(
            Profile(
                user_id=data["user_id"],
                email=data["email"],
                full_name=data["full_name"],
                phone=data["phone"],
            )
        )
        logger.info("profile created from event", extra={"user_id": data["user_id"]})
