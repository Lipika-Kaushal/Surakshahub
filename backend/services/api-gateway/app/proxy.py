"""Reverse proxy route implementing GW-01..GW-05 (specs/api-gateway.spec.md)."""

from __future__ import annotations

import logging

import httpx
from fastapi import APIRouter, Request, Response

from app.config import Settings
from app.ratelimit import FixedWindowRateLimiter
from suraksha_common.errors import AppError, ForbiddenError, NotFoundError
from suraksha_common.logging import correlation_id_var
from suraksha_common.security import Role, decode_token

logger = logging.getLogger(__name__)
router = APIRouter()

FORWARD_REQUEST_HEADERS = ("authorization", "content-type", "accept", "idempotency-key")
FORWARD_RESPONSE_HEADERS = ("content-type",)
AUTH_SENSITIVE_PATHS = ("auth/login", "auth/register")


def client_ip(request: Request, settings: Settings) -> str:
    if settings.trust_forwarded_for:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _check_rate_limit(request: Request, settings: Settings, path: str) -> None:
    limiter: FixedWindowRateLimiter = request.app.state.rate_limiter
    ip = client_ip(request, settings)
    if not limiter.allow(f"all:{ip}", settings.rate_limit_per_minute):
        raise AppError(429, "RATE_LIMITED", "Too many requests, slow down")
    if path.startswith(AUTH_SENSITIVE_PATHS) and not limiter.allow(
        f"auth:{ip}", settings.auth_rate_limit_per_minute
    ):
        raise AppError(429, "RATE_LIMITED", "Too many authentication attempts")


def _check_token(request: Request, settings: Settings, prefix: str) -> None:
    header = request.headers.get("authorization")
    role: Role | None = None
    if header:
        scheme, _, token = header.partition(" ")
        if scheme.lower() != "bearer" or not token:
            raise AppError(401, "UNAUTHENTICATED", "Unsupported authorization scheme")
        principal = decode_token(token, settings.jwt_secret.get_secret_value(), settings.jwt_issuer)
        role = principal.role
        if role == Role.SERVICE:
            raise ForbiddenError("Service tokens are not accepted from outside")
    if prefix == "admin":
        if role is None:
            raise AppError(401, "UNAUTHENTICATED", "Authentication required")
        if role != Role.ADMIN:
            raise ForbiddenError()


@router.api_route(
    "/api/v1/{path:path}",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    include_in_schema=False,
)
async def proxy(path: str, request: Request) -> Response:
    settings: Settings = request.app.state.settings
    prefix = path.split("/", 1)[0]
    upstream = settings.routes().get(prefix)
    if upstream is None:
        raise NotFoundError("Unknown API route")
    _check_rate_limit(request, settings, path)
    _check_token(request, settings, prefix)

    body = await request.body()
    if len(body) > settings.max_body_bytes:
        raise AppError(413, "PAYLOAD_TOO_LARGE", "Request body too large")

    headers = {k: v for k, v in request.headers.items() if k.lower() in FORWARD_REQUEST_HEADERS}
    headers["X-Correlation-ID"] = correlation_id_var.get() or ""
    headers["X-Forwarded-For"] = client_ip(request, settings)
    client: httpx.AsyncClient = request.app.state.http
    try:
        upstream_response = await client.request(
            request.method,
            f"{upstream}/api/v1/{path}",
            params=request.query_params,
            content=body,
            headers=headers,
        )
    except httpx.HTTPError as exc:
        logger.warning("upstream unreachable", extra={"prefix": prefix, "error": str(exc)})
        raise AppError(502, "UPSTREAM_UNAVAILABLE", "Service temporarily unavailable") from exc

    out_headers = {
        k: v for k, v in upstream_response.headers.items() if k.lower() in FORWARD_RESPONSE_HEADERS
    }
    return Response(
        content=upstream_response.content,
        status_code=upstream_response.status_code,
        headers=out_headers,
    )
