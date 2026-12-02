from __future__ import annotations

from decimal import Decimal

import httpx
import pytest
from fastapi import APIRouter, Depends
from fastapi.testclient import TestClient

from suraksha_common.app_factory import create_service_app
from suraksha_common.config import BaseServiceSettings
from suraksha_common.errors import AppError, UpstreamUnavailableError
from suraksha_common.events import InMemoryEventBus
from suraksha_common.http import CircuitBreaker, ServiceClient
from suraksha_common.logging import sanitize_correlation_id
from suraksha_common.money import to_money
from suraksha_common.security import Principal, Role, decode_token, require_roles
from suraksha_common.testing import TEST_ISSUER, TEST_JWT_SECRET, settings_kwargs, token_for


def make_settings(**kw: object) -> BaseServiceSettings:
    return BaseServiceSettings(**settings_kwargs("common-test", **kw))  # type: ignore[arg-type]


def make_app() -> TestClient:
    router = APIRouter()

    @router.get("/admin-only")
    def admin_only(p: Principal = Depends(require_roles(Role.ADMIN))) -> dict[str, str]:
        return {"sub": p.subject}

    @router.get("/boom")
    def boom() -> None:
        raise AppError(400, "SOME_RULE", "rule broken")

    app = create_service_app(settings=make_settings(), routers=[router])
    return TestClient(app, raise_server_exceptions=False)


def test_short_jwt_secret_rejected() -> None:
    with pytest.raises(ValueError, match="at least 32"):
        make_settings(jwt_secret="short")


def test_money_rounds_half_up() -> None:
    assert to_money(Decimal("1.005")) == Decimal("1.01")
    assert str(to_money(10)) == "10.00"


def test_decode_valid_and_expired_and_tampered() -> None:
    p = decode_token(token_for(Role.CLIENT, "u1"), TEST_JWT_SECRET, TEST_ISSUER)
    assert p.user_id == "u1"
    assert p.role is Role.CLIENT
    with pytest.raises(AppError) as exc:
        decode_token(token_for(Role.CLIENT, ttl_minutes=-1), TEST_JWT_SECRET, TEST_ISSUER)
    assert exc.value.code == "TOKEN_EXPIRED"
    with pytest.raises(AppError):
        decode_token(token_for(Role.CLIENT) + "x", TEST_JWT_SECRET, TEST_ISSUER)
    with pytest.raises(AppError):
        decode_token(
            token_for(Role.CLIENT), "another-secret-of-sufficient-length-000000", TEST_ISSUER
        )


def test_rbac_and_error_body_and_correlation() -> None:
    with make_app() as client:
        assert client.get("/admin-only").status_code == 401
        r = client.get("/admin-only", headers={"Authorization": f"Bearer {token_for(Role.CLIENT)}"})
        assert r.status_code == 403
        assert r.json()["error"]["code"] == "FORBIDDEN"
        r = client.get("/admin-only", headers={"Authorization": f"Bearer {token_for(Role.ADMIN)}"})
        assert r.status_code == 200
        r = client.get("/admin-only", headers={"Authorization": "Basic abc"})
        assert r.status_code == 401
        r = client.get("/boom", headers={"X-Correlation-ID": "abc-123"})
        assert r.status_code == 400
        assert r.json()["error"] == {
            "code": "SOME_RULE",
            "message": "rule broken",
            "details": None,
            "correlation_id": "abc-123",
        }
        assert r.headers["X-Correlation-ID"] == "abc-123"
        assert client.get("/health").json()["status"] == "ok"
        assert client.get("/ready").status_code == 200


def test_correlation_id_sanitized() -> None:
    assert sanitize_correlation_id("ok-123") == "ok-123"
    assert sanitize_correlation_id("bad\nvalue") != "bad\nvalue"


def test_in_memory_bus_roundtrip() -> None:
    bus = InMemoryEventBus("svc")
    got: list[str] = []
    bus.subscribe("x.happened", lambda e: got.append(e.data["amount"]))
    bus.publish("x.happened", {"amount": str(Decimal("1.50"))})
    assert got == ["1.50"]
    assert bus.of_type("x.happened")[0].producer == "svc"


def test_service_client_404_retry_and_breaker() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        assert request.headers["authorization"].startswith("Bearer ")
        if request.url.path == "/missing":
            return httpx.Response(404)
        if request.url.path == "/ok":
            return httpx.Response(200, json={"a": 1})
        return httpx.Response(503)

    breaker = CircuitBreaker(failure_threshold=1, reset_timeout=60)
    client = ServiceClient(
        base_url="http://up",
        settings=make_settings(),
        transport=httpx.MockTransport(handler),
        retries=1,
        breaker=breaker,
    )
    assert client.get_json("/ok") == {"a": 1}
    assert client.get_json("/missing") is None
    with pytest.raises(UpstreamUnavailableError):
        client.get_json("/down")
    before = calls["n"]
    with pytest.raises(UpstreamUnavailableError):
        client.get_json("/ok")  # circuit open: no call made
    assert calls["n"] == before


def test_service_client_post_json_is_not_retried() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        assert request.method == "POST"
        if request.url.path == "/ok":
            return httpx.Response(201, json={"id": "q1"})
        if request.url.path == "/bad":
            return httpx.Response(400, json={"error": {"code": "AGE_OUT_OF_RANGE"}})
        if request.url.path == "/text":
            return httpx.Response(400, content=b"nope")
        return httpx.Response(500)

    client = ServiceClient(
        base_url="http://up",
        settings=make_settings(),
        transport=httpx.MockTransport(handler),
        breaker=CircuitBreaker(failure_threshold=1, reset_timeout=60),
    )
    assert client.post_json("/ok", {"a": 1}) == (201, {"id": "q1"})
    assert client.post_json("/bad", {})[0] == 400
    assert client.post_json("/text", {}) == (400, {})
    before = calls["n"]
    with pytest.raises(UpstreamUnavailableError):
        client.post_json("/down", {})
    assert calls["n"] == before + 1  # exactly one attempt
    with pytest.raises(UpstreamUnavailableError):
        client.post_json("/ok", {})  # circuit open
    assert calls["n"] == before + 1


def test_service_client_post_transport_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down", request=request)

    client = ServiceClient(
        base_url="http://up", settings=make_settings(), transport=httpx.MockTransport(handler)
    )
    with pytest.raises(UpstreamUnavailableError):
        client.post_json("/x", {})


def test_clock_helpers() -> None:
    from datetime import UTC, datetime

    from suraksha_common.clock import ensure_utc, utcnow

    assert utcnow().tzinfo is UTC
    assert ensure_utc(datetime(2026, 1, 1)).tzinfo is UTC


def test_contract_helper(tmp_path: object) -> None:
    import json
    from pathlib import Path

    import jsonschema

    from suraksha_common.testing import assert_matches_contract

    doc = {
        "components": {
            "schemas": {
                "Thing": {
                    "type": "object",
                    "properties": {"id": {"type": "string"}},
                    "required": ["id"],
                }
            }
        }
    }
    path = Path(str(tmp_path)) / "c.json"
    path.write_text(json.dumps(doc))
    assert_matches_contract(str(path), "Thing", {"id": "1"})
    with pytest.raises(jsonschema.ValidationError):
        assert_matches_contract(str(path), "Thing", {})


def test_database_ping_and_unhandled_error() -> None:
    from suraksha_common.db import Database

    assert Database("sqlite://").ping() is True
    assert Database("sqlite:////nonexistent-dir/x.db").ping() is False

    router = APIRouter()

    @router.get("/crash")
    def crash() -> None:
        raise RuntimeError("secret internals")

    app = create_service_app(settings=make_settings(), routers=[router])
    with TestClient(app, raise_server_exceptions=False) as client:
        r = client.get("/crash")
        assert r.status_code == 500
        assert "secret" not in r.text
        assert client.get("/nope").json()["error"]["code"] == "NOT_FOUND"
