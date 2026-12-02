#!/usr/bin/env python3
"""Broker-less local smoke test: runs all 9 services as real uvicorn processes (SQLite files,
in-memory event bus) behind the real gateway, and drives the CLIENT/ADMIN flow over HTTP.

Verifies: gateway routing + JWT checks, real service-to-service REST calls with service tokens
(calc->catalog, policy->calc/catalog, payment->policy) and idempotent payment.
Cannot verify: cross-service events (needs RabbitMQ) — policy activation, notifications and admin
KPIs are reported as NOT VERIFIED here. Use the docker-compose e2e suite for those.
"""

from __future__ import annotations

import os
import secrets
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
SERVICES = {
    "auth-service": 18001,
    "customer-service": 18002,
    "catalog-service": 18003,
    "premium-calculation-service": 18004,
    "policy-service": 18005,
    "payment-service": 18006,
    "notification-service": 18007,
    "admin-service": 18008,
    "api-gateway": 18080,
}


def url(svc: str) -> str:
    return f"http://127.0.0.1:{SERVICES[svc]}"


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="surakshahub-smoke-"))
    secret = secrets.token_urlsafe(48)
    admin_email, admin_pw = "admin@smoke.example.com", "SmokeAdmin123"
    common = {
        "JWT_SECRET": secret,
        "ENVIRONMENT": "development",
        "EVENT_BUS": "memory",
        "LOG_LEVEL": "WARNING",
        "CATALOG_URL": url("catalog-service"),
        "CALCULATION_URL": url("premium-calculation-service"),
        "POLICY_URL": url("policy-service"),
        "AUTH_URL": url("auth-service"),
        "CUSTOMER_URL": url("customer-service"),
        "PAYMENT_URL": url("payment-service"),
        "NOTIFICATION_URL": url("notification-service"),
        "ADMIN_URL": url("admin-service"),
    }
    procs: list[subprocess.Popen[bytes]] = []
    try:
        for svc, port in SERVICES.items():
            env = {**os.environ, **common}
            if svc != "api-gateway":
                env["DATABASE_URL"] = f"sqlite:///{tmp / (svc + '.db')}"
            if svc == "auth-service":
                env |= {"ADMIN_BOOTSTRAP_EMAIL": admin_email, "ADMIN_BOOTSTRAP_PASSWORD": admin_pw}
            if svc == "catalog-service":
                env["SEED_DEMO_PRODUCTS"] = "true"
            procs.append(
                subprocess.Popen(
                    [
                        sys.executable,
                        "-m",
                        "uvicorn",
                        "app.main:create_app",
                        "--factory",
                        "--port",
                        str(port),
                        "--log-level",
                        "warning",
                    ],
                    cwd=ROOT / "backend" / "services" / svc,
                    env=env,
                    stdout=subprocess.DEVNULL,
                    stderr=open(tmp / f"{svc}.log", "wb"),  # noqa: SIM115
                )
            )
        for svc in SERVICES:
            for _ in range(60):
                try:
                    if httpx.get(f"{url(svc)}/health", timeout=1).status_code == 200:
                        break
                except httpx.HTTPError:
                    time.sleep(0.25)
            else:
                print(f"FAIL {svc} did not become healthy (log: {tmp / (svc + '.log')})")
                return 1
        print("ok   all 9 services healthy")
        return run_flow(
            httpx.Client(base_url=url("api-gateway"), timeout=10), admin_email, admin_pw
        )
    finally:
        for p in procs:
            p.terminate()
        for p in procs:
            p.wait(timeout=10)


def check(label: str, condition: bool, detail: object = "") -> None:
    print(
        f"{'ok  ' if condition else 'FAIL'} {label}" + (f"  -> {detail}" if not condition else "")
    )
    if not condition:
        raise SystemExit(1)


def run_flow(http: httpx.Client, admin_email: str, admin_pw: str) -> int:
    email = f"smoke-{uuid.uuid4().hex[:6]}@example.com"
    r = http.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "Smoke1234",
            "full_name": "Smoke User",
            "phone": "9876543210",
        },
    )
    check("register via gateway -> auth-service", r.status_code == 201, r.text)
    tok = http.post("/api/v1/auth/login", json={"email": email, "password": "Smoke1234"}).json()
    h = {"Authorization": f"Bearer {tok['access_token']}"}

    products = http.get("/api/v1/catalog/products").json()
    check("catalog seeded (4 products)", products["total"] == 4, products)
    health = next(p for p in products["items"] if p["category"] == "HEALTH")

    q = http.post(
        "/api/v1/quotes",
        headers=h,
        json={
            "product_id": health["id"],
            "age": 35,
            "sum_insured": "500000",
            "term_years": 1,
            "smoker": True,
            "riders": ["CRITICAL_ILLNESS"],
        },
    )
    check("quote: calc -> catalog sync call (service JWT)", q.status_code == 201, q.text)
    check(
        "quote: spec worked example total 2360.00", q.json()["total_payable"] == "2360.00", q.json()
    )

    pol = http.post("/api/v1/policies", headers=h, json={"quote_id": q.json()["id"]})
    check("purchase: policy -> calc + catalog sync calls", pol.status_code == 201, pol.text)
    check("purchase: premium taken from quote", pol.json()["premium_amount"] == "2360.00")

    key = {"Idempotency-Key": uuid.uuid4().hex}
    pay = http.post(
        "/api/v1/payments",
        headers={**h, **key},
        json={"policy_id": pol.json()["id"], "method": "UPI"},
    )
    check("payment: payment -> policy sync call", pay.status_code == 201, pay.text)
    check("payment: amount from policy", pay.json()["amount"] == "2360.00")
    again = http.post(
        "/api/v1/payments",
        headers={**h, **key},
        json={"policy_id": pol.json()["id"], "method": "UPI"},
    )
    check(
        "payment: idempotent replay",
        again.status_code == 200 and again.json()["id"] == pay.json()["id"],
    )

    check(
        "rbac: CLIENT blocked from /admin at gateway",
        http.get("/api/v1/admin/dashboard", headers=h).status_code == 403,
    )
    check(
        "auth: garbage token rejected",
        http.get("/api/v1/policies/mine", headers={"Authorization": "Bearer x"}).status_code == 401,
    )
    adm = http.post("/api/v1/auth/login", json={"email": admin_email, "password": admin_pw}).json()
    ah = {"Authorization": f"Bearer {adm['access_token']}"}
    check("admin: bootstrap admin can log in", adm["user"]["role"] == "ADMIN")
    check(
        "admin: lists all policies", http.get("/api/v1/policies", headers=ah).json()["total"] == 1
    )
    check(
        "admin: dashboard reachable",
        http.get("/api/v1/admin/dashboard", headers=ah).status_code == 200,
    )
    print(
        "NOT VERIFIED (needs RabbitMQ): policy activation, notifications, admin KPIs, "
        "profile-from-event. Run tests/e2e against docker compose."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
