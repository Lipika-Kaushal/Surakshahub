"""Auth business logic. No FastAPI imports here."""

from __future__ import annotations

import hashlib
import logging
import secrets
from datetime import timedelta

import bcrypt
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import RefreshToken, User
from app.schemas import LoginIn, RegisterIn, TokenPair, UserOut, UserPage
from suraksha_common.clock import ensure_utc, utcnow
from suraksha_common.errors import ConflictError, NotFoundError, UnauthenticatedError
from suraksha_common.events import EventBus
from suraksha_common.security import Role, create_access_token

logger = logging.getLogger(__name__)


def _hash_refresh(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class AuthService:
    def __init__(self, settings: Settings, bus: EventBus) -> None:
        self.settings = settings
        self.bus = bus
        # Used to equalise timing when the email is unknown (no user-enumeration oracle).
        self._dummy_hash = bcrypt.hashpw(
            b"dummy-password-1", bcrypt.gensalt(settings.bcrypt_rounds)
        )

    def _hash_password(self, password: str) -> str:
        salt = bcrypt.gensalt(self.settings.bcrypt_rounds)
        return bcrypt.hashpw(password.encode(), salt).decode()

    def _create_user(self, session: Session, data: RegisterIn, role: Role) -> User:
        email = data.email.lower()
        if session.scalar(select(User).where(User.email == email)) is not None:
            raise ConflictError("EMAIL_TAKEN", "An account with this email already exists")
        user = User(
            email=email,
            password_hash=self._hash_password(data.password),
            full_name=data.full_name,
            phone=data.phone,
            role=role.value,
        )
        session.add(user)
        session.commit()
        return user

    def _publish_user_registered(self, user: User) -> None:
        self.bus.publish(
            "user.registered",
            {
                "user_id": user.id,
                "email": user.email,
                "full_name": user.full_name,
                "phone": user.phone,
                "role": user.role,
            },
        )

    def register(self, session: Session, data: RegisterIn) -> UserOut:
        user = self._create_user(session, data, Role.CLIENT)
        self._publish_user_registered(user)
        logger.info("user registered", extra={"user_id": user.id})
        return UserOut.model_validate(user)

    def _issue_tokens(self, session: Session, user: User) -> TokenPair:
        access = create_access_token(
            subject=user.id,
            role=Role(user.role),
            email=user.email,
            secret=self.settings.jwt_secret.get_secret_value(),
            issuer=self.settings.jwt_issuer,
            ttl_minutes=self.settings.access_token_ttl_minutes,
        )
        refresh = secrets.token_urlsafe(32)
        session.add(
            RefreshToken(
                user_id=user.id,
                token_hash=_hash_refresh(refresh),
                expires_at=utcnow() + timedelta(days=self.settings.refresh_token_ttl_days),
            )
        )
        session.commit()
        return TokenPair(
            access_token=access,
            refresh_token=refresh,
            expires_in=self.settings.access_token_ttl_minutes * 60,
            user=UserOut.model_validate(user),
        )

    def login(self, session: Session, data: LoginIn) -> TokenPair:
        user = session.scalar(select(User).where(User.email == data.email.lower()))
        stored = user.password_hash.encode() if user else self._dummy_hash
        valid = bcrypt.checkpw(data.password.encode(), stored)
        if user is None or not valid or not user.is_active:
            logger.warning("login failed")
            raise UnauthenticatedError("Invalid email or password", code="INVALID_CREDENTIALS")
        return self._issue_tokens(session, user)

    def _active_refresh(self, session: Session, token: str) -> RefreshToken | None:
        row = session.scalar(
            select(RefreshToken).where(RefreshToken.token_hash == _hash_refresh(token))
        )
        if row is None or row.revoked_at is not None or ensure_utc(row.expires_at) <= utcnow():
            return None
        return row

    def refresh(self, session: Session, token: str) -> TokenPair:
        row = self._active_refresh(session, token)
        user = session.get(User, row.user_id) if row else None
        if row is None or user is None or not user.is_active:
            raise UnauthenticatedError("Invalid refresh token", code="INVALID_REFRESH_TOKEN")
        row.revoked_at = utcnow()
        return self._issue_tokens(session, user)

    def logout(self, session: Session, token: str) -> None:
        row = self._active_refresh(session, token)
        if row is not None:
            row.revoked_at = utcnow()
            session.commit()

    def get_user(self, session: Session, user_id: str) -> UserOut:
        user = session.get(User, user_id)
        if user is None:
            raise NotFoundError("User not found")
        return UserOut.model_validate(user)

    def list_users(self, session: Session, limit: int, offset: int) -> UserPage:
        total = session.scalar(select(func.count()).select_from(User)) or 0
        rows = session.scalars(
            select(User).order_by(User.created_at.desc()).limit(limit).offset(offset)
        ).all()
        return UserPage(items=[UserOut.model_validate(u) for u in rows], total=total)

    def bootstrap_admin(self, session: Session) -> None:
        email = self.settings.admin_bootstrap_email
        password = self.settings.admin_bootstrap_password
        if not email or not password:
            return
        if session.scalar(select(User).where(User.email == email.lower())) is not None:
            return
        data = RegisterIn(
            email=email,
            password=password.get_secret_value(),
            full_name="SurakshaHub Admin",
            phone="0000000000",
        )
        self._create_user(session, data, Role.ADMIN)
        logger.info("bootstrap admin created")

    def bootstrap_demo_client(self, session: Session) -> None:
        if self.settings.environment != "development":
            return
        email = self.settings.demo_bootstrap_email
        password = self.settings.demo_bootstrap_password
        if not email or not password:
            return
        if session.scalar(select(User).where(User.email == email.lower())) is not None:
            return
        data = RegisterIn(
            email=email,
            password=password.get_secret_value(),
            full_name="SurakshaHub Demo User",
            phone="0000000000",
        )
        user = self._create_user(session, data, Role.CLIENT)
        self._publish_user_registered(user)
        logger.info("bootstrap demo client created")
