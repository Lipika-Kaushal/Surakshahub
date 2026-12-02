"""JWT handling and FastAPI auth dependencies (RBAC)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Any

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from suraksha_common.errors import ForbiddenError, UnauthenticatedError

SERVICE_TOKEN_TTL_MINUTES = 5


class Role(StrEnum):
    CLIENT = "CLIENT"
    ADMIN = "ADMIN"
    SERVICE = "SERVICE"


@dataclass(frozen=True)
class Principal:
    subject: str
    role: Role
    email: str | None = None

    @property
    def user_id(self) -> str:
        return self.subject

    @property
    def is_admin(self) -> bool:
        return self.role == Role.ADMIN

    @property
    def is_service(self) -> bool:
        return self.role == Role.SERVICE


def create_access_token(
    *,
    subject: str,
    role: Role,
    secret: str,
    issuer: str,
    ttl_minutes: int,
    email: str | None = None,
    algorithm: str = "HS256",
) -> str:
    now = datetime.now(UTC)
    claims: dict[str, Any] = {
        "sub": subject,
        "role": role.value,
        "type": "access",
        "iss": issuer,
        "iat": now,
        "exp": now + timedelta(minutes=ttl_minutes),
    }
    if email:
        claims["email"] = email
    return jwt.encode(claims, secret, algorithm=algorithm)


def mint_service_token(service_name: str, secret: str, issuer: str) -> str:
    return create_access_token(
        subject=service_name,
        role=Role.SERVICE,
        secret=secret,
        issuer=issuer,
        ttl_minutes=SERVICE_TOKEN_TTL_MINUTES,
    )


def decode_token(token: str, secret: str, issuer: str, algorithm: str = "HS256") -> Principal:
    try:
        claims = jwt.decode(
            token,
            secret,
            algorithms=[algorithm],
            issuer=issuer,
            options={"require": ["exp", "iat", "sub", "iss"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise UnauthenticatedError("Token has expired", code="TOKEN_EXPIRED") from exc
    except jwt.PyJWTError as exc:
        raise UnauthenticatedError("Invalid token") from exc
    if claims.get("type") != "access":
        raise UnauthenticatedError("Invalid token type")
    try:
        role = Role(str(claims.get("role")))
    except ValueError as exc:
        raise UnauthenticatedError("Invalid token role") from exc
    return Principal(subject=str(claims["sub"]), role=role, email=claims.get("email"))


_bearer = HTTPBearer(auto_error=False)


def get_optional_principal(
    request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(_bearer)
) -> Principal | None:
    if credentials is None:
        if request.headers.get("authorization"):
            raise UnauthenticatedError("Unsupported authorization scheme")
        return None
    settings = request.app.state.settings
    return decode_token(
        credentials.credentials,
        settings.jwt_secret.get_secret_value(),
        settings.jwt_issuer,
        settings.jwt_algorithm,
    )


def get_current_principal(
    principal: Principal | None = Depends(get_optional_principal),
) -> Principal:
    if principal is None:
        raise UnauthenticatedError()
    return principal


def require_roles(*roles: Role) -> Callable[..., Principal]:
    allowed = frozenset(roles)

    def _dependency(principal: Principal = Depends(get_current_principal)) -> Principal:
        if principal.role not in allowed:
            raise ForbiddenError()
        return principal

    return _dependency
