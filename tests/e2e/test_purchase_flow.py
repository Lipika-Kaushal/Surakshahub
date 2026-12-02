"""End-to-end CLIENT + ADMIN workflows against the real docker-compose stack (gateway URL).

Requires: docker compose stack running (Postgres + RabbitMQ + all services).
Run:      E2E_BASE_URL=http://localhost:8080 ADMIN_BOOTSTRAP_EMAIL=... \
          ADMIN_BOOTSTRAP_PASSWORD=... pytest tests/e2e -q
"""

from __future__ import annotations

import time
import uuid
from typing import Any

import httpx


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def wait_for(fn: Any, timeout: float = 30.0) -> Any:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = fn()
        if result:
            return result
        time.sleep(1)
    raise AssertionError("condition not met before timeout (events not flowing?)")


def test_client_and_admin_workflows(http: httpx.Client, admin_credentials: dict[str, str]) -> None:
    email = f"e2e-{uuid.uuid4().hex[:8]}@example.com"
    password = "E2eSecret123"

    # CLIENT: register + login
    r = http.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "full_name": "E2E <b>User</b>",
            "phone": "9876543210",
        },
    )
    assert r.status_code == 201, r.text
    tokens = http.post("/api/v1/auth/login", json={"email": email, "password": password}).json()
    client_h = bearer(tokens["access_token"])

    # CLIENT: browse + calculate
    products = http.get("/api/v1/catalog/products", params={"category": "HEALTH"}).json()
    product = products["items"][0]
    quote = http.post(
        "/api/v1/quotes",
        headers=client_h,
        json={
            "product_id": product["id"],
            "age": 35,
            "sum_insured": product["min_sum_insured"],
            "term_years": product["allowed_terms"][0],
            "smoker": False,
            "riders": [],
        },
    )
    assert quote.status_code == 201, quote.text
    q = quote.json()

    # CLIENT: purchase + pay (idempotent)
    policy = http.post("/api/v1/policies", headers=client_h, json={"quote_id": q["id"]}).json()
    assert policy["status"] == "PENDING_PAYMENT"
    assert policy["premium_amount"] == q["total_payable"]
    key = {"Idempotency-Key": uuid.uuid4().hex}
    pay = http.post(
        "/api/v1/payments",
        headers={**client_h, **key},
        json={"policy_id": policy["id"], "method": "UPI"},
    )
    assert pay.status_code == 201, pay.text
    replay = http.post(
        "/api/v1/payments",
        headers={**client_h, **key},
        json={"policy_id": policy["id"], "method": "UPI"},
    )
    assert replay.status_code == 200
    assert replay.json()["id"] == pay.json()["id"]

    # async: payment.completed -> policy ACTIVE -> policy.issued -> notification
    active = wait_for(
        lambda: (
            (p := http.get(f"/api/v1/policies/{policy['id']}", headers=client_h).json())["status"]
            == "ACTIVE"
            and p
        )
    )
    assert active["policy_number"].startswith("SH-")
    wait_for(
        lambda: any(
            n["event_type"] == "policy.issued"
            for n in http.get("/api/v1/notifications/mine", headers=client_h).json()["items"]
        )
    )
    profile = wait_for(lambda: http.get("/api/v1/customers/me", headers=client_h).json())
    assert profile["email"] == email

    # Security: CLIENT cannot reach ADMIN; invalid token rejected; SQLi is just data
    assert http.get("/api/v1/admin/dashboard", headers=client_h).status_code == 403
    assert http.get("/api/v1/policies/mine", headers=bearer("garbage")).status_code == 401
    assert (
        http.post(
            "/api/v1/auth/login", json={"email": "x@example.com", "password": "' OR 1=1 --"}
        ).status_code
        == 401
    )

    # ADMIN: login, dashboard, product management, see the policy
    admin = http.post("/api/v1/auth/login", json=admin_credentials).json()
    assert admin["user"]["role"] == "ADMIN"
    admin_h = bearer(admin["access_token"])
    dash = wait_for(
        lambda: (
            (d := http.get("/api/v1/admin/dashboard", headers=admin_h).json())["payments_completed"]
            >= 1
            and d
        )
    )
    assert dash["policies_issued"] >= 1
    code = f"E2E-{uuid.uuid4().hex[:6].upper()}"
    created = http.post(
        "/api/v1/catalog/products",
        headers=admin_h,
        json={
            "code": code,
            "name": "E2E Plan",
            "category": "TRAVEL",
            "insurer_name": "E2E",
            "base_rate_per_thousand": "1.5",
            "min_sum_insured": "100000",
            "max_sum_insured": "500000",
            "min_age": 1,
            "max_age": 70,
            "allowed_terms": [1],
        },
    )
    assert created.status_code == 201, created.text
    assert (
        http.delete(f"/api/v1/catalog/products/{created.json()['id']}", headers=admin_h).status_code
        == 204
    )
    all_policies = http.get("/api/v1/policies", headers=admin_h).json()
    assert any(p["id"] == policy["id"] for p in all_policies["items"])
    assert (
        http.post("/api/v1/policies", headers=admin_h, json={"quote_id": q["id"]}).status_code
        == 403
    )
