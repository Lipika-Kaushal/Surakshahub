from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from suraksha_common.security import Role
from suraksha_common.testing import auth_header, token_for
from tests.conftest import Upstream, make_client


@pytest.mark.parametrize(
    ("path", "host"),
    [
        ("/api/v1/auth/login", "auth-service"),
        ("/api/v1/customers/me", "customer-service"),
        ("/api/v1/catalog/products", "catalog-service"),
        ("/api/v1/quotes", "premium-calculation-service"),
        ("/api/v1/policies/mine", "policy-service"),
        ("/api/v1/payments/mine", "payment-service"),
        ("/api/v1/notifications/mine", "notification-service"),
        ("/api/v1/assistant/documents", "assistant-service"),
    ],
)
def test_gw_01_routing(client: TestClient, upstream: Upstream, path: str, host: str) -> None:
    r = client.get(path, params={"x": "1"})
    assert r.status_code == 200
    assert r.json() == {"host": host, "path": path}
    assert upstream.requests[-1].url.params["x"] == "1"


def test_gw_01_forwards_only_allowed_headers(client: TestClient, upstream: Upstream) -> None:
    headers = {
        **auth_header(Role.CLIENT),
        "Idempotency-Key": "k-12345678",
        "Cookie": "a=b",
        "X-Correlation-ID": "cid-1",
    }
    r = client.post("/api/v1/payments", json={"a": 1}, headers=headers)
    assert r.status_code == 200
    sent = upstream.requests[-1]
    assert sent.headers["idempotency-key"] == "k-12345678"
    assert sent.headers["x-correlation-id"] == "cid-1"
    assert "cookie" not in sent.headers
    assert "x-internal" not in r.headers
    assert r.headers["X-Correlation-ID"] == "cid-1"


def test_gw_01_routes_assistant_ask(client: TestClient, upstream: Upstream) -> None:
    r = client.post("/api/v1/assistant/ask", json={"question": "What is covered?"})

    assert r.status_code == 200
    assert r.json() == {"host": "assistant-service", "path": "/api/v1/assistant/ask"}


def test_gw_01_unknown_prefix(client: TestClient) -> None:
    r = client.get("/api/v1/claims/1")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "NOT_FOUND"


def test_gw_02_token_prevalidation(client: TestClient, upstream: Upstream) -> None:
    expired = token_for(Role.CLIENT, ttl_minutes=-1)
    r = client.get("/api/v1/policies/mine", headers={"Authorization": f"Bearer {expired}"})
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "TOKEN_EXPIRED"
    assert (
        client.get("/api/v1/policies/mine", headers={"Authorization": "Basic x"}).status_code == 401
    )
    svc = auth_header(Role.SERVICE, "policy-service")
    assert client.get("/api/v1/quotes/1", headers=svc).status_code == 403
    assert upstream.requests == []


def test_gw_02_admin_prefix_requires_admin(client: TestClient) -> None:
    assert client.get("/api/v1/admin/dashboard").status_code == 401
    assert (
        client.get("/api/v1/admin/dashboard", headers=auth_header(Role.CLIENT)).status_code == 403
    )
    r = client.get("/api/v1/admin/dashboard", headers=auth_header(Role.ADMIN))
    assert r.status_code == 200
    assert r.json()["host"] == "admin-service"


def test_gw_03_rate_limits(upstream: Upstream) -> None:
    with make_client(upstream, rate_limit_per_minute=5, auth_rate_limit_per_minute=2) as c:
        login = {"email": "a@example.com", "password": "x"}
        assert c.post("/api/v1/auth/login", json=login).status_code == 200
        assert c.post("/api/v1/auth/login", json=login).status_code == 200
        limited = c.post("/api/v1/auth/login", json=login)
        assert limited.status_code == 429
        assert limited.json()["error"]["code"] == "RATE_LIMITED"
        assert c.get("/api/v1/catalog/products").status_code == 200
        assert c.get("/api/v1/catalog/products").status_code == 200
        assert c.get("/api/v1/catalog/products").status_code == 429


def test_gw_04_security_headers_and_cors(client: TestClient) -> None:
    r = client.get("/api/v1/catalog/products")
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["X-Frame-Options"] == "DENY"
    assert r.headers["X-Correlation-ID"]
    ok = client.options(
        "/api/v1/catalog/products",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"},
    )
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:5173"
    evil = client.options(
        "/api/v1/catalog/products",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"},
    )
    assert "access-control-allow-origin" not in evil.headers


def test_gw_05_upstream_down(client: TestClient, upstream: Upstream) -> None:
    upstream.down = True
    r = client.get("/api/v1/catalog/products")
    assert r.status_code == 502
    assert r.json()["error"]["code"] == "UPSTREAM_UNAVAILABLE"


def test_body_too_large(upstream: Upstream) -> None:
    with make_client(upstream, max_body_bytes=1024) as c:
        r = c.post("/api/v1/quotes", content=b"x" * 2048, headers={"Content-Type": "text/plain"})
        assert r.status_code == 413


def test_health(client: TestClient) -> None:
    assert client.get("/health").json()["service"] == "api-gateway"
