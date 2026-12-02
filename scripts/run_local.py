#!/usr/bin/env python3
"""Run the whole backend locally WITHOUT Docker: every service as a uvicorn process with a SQLite
file and the gateway on http://localhost:8080 (what the frontend dev server expects).

Usage (from repo root):  python scripts/run_local.py        # Ctrl+C stops everything

Data, logs and a dev-only JWT secret live in .localdev/ (git-ignored), so logins and documents
survive restarts. Delete that folder to start fresh.

Limitation: no RabbitMQ, so events don't cross processes. A paid policy stays PENDING_PAYMENT, and
notifications, admin KPIs and catalog->assistant refresh don't update. Use `make up` (Docker) for
the full event flow.
"""

from __future__ import annotations

import os
import secrets
import signal
import subprocess
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / ".localdev"
SERVICES = {
    "auth-service": 8001,
    "customer-service": 8002,
    "catalog-service": 8003,
    "premium-calculation-service": 8004,
    "policy-service": 8005,
    "payment-service": 8006,
    "notification-service": 8007,
    "admin-service": 8008,
    "assistant-service": 8009,
    "api-gateway": 8080,
}
ADMIN_EMAIL = os.environ.get("ADMIN_BOOTSTRAP_EMAIL", "admin@surakshahub.example.com")
ADMIN_PASSWORD = os.environ.get("ADMIN_BOOTSTRAP_PASSWORD", "LocalAdmin123")
DEMO_EMAIL, DEMO_PASSWORD = "demo@surakshahub.example.com", "DemoUser123"


def url(svc: str) -> str:
    return f"http://127.0.0.1:{SERVICES[svc]}"


def jwt_secret() -> str:
    path = DATA / "jwt_secret"
    if not path.exists():
        path.write_text(secrets.token_urlsafe(48))
    return path.read_text().strip()


def main() -> int:
    DATA.mkdir(exist_ok=True)
    common = {
        "JWT_SECRET": jwt_secret(),
        "ENVIRONMENT": "development",
        "EVENT_BUS": "memory",
        "LOG_LEVEL": "INFO",
        "AUTH_URL": url("auth-service"),
        "CUSTOMER_URL": url("customer-service"),
        "CATALOG_URL": url("catalog-service"),
        "CALCULATION_URL": url("premium-calculation-service"),
        "POLICY_URL": url("policy-service"),
        "PAYMENT_URL": url("payment-service"),
        "NOTIFICATION_URL": url("notification-service"),
        "ADMIN_URL": url("admin-service"),
        "ASSISTANT_URL": url("assistant-service"),
        "CORS_ORIGINS": '["http://localhost:5173","http://127.0.0.1:5173"]',
    }
    llm = "anthropic" if os.environ.get("ANTHROPIC_API_KEY") else "extractive"
    procs: dict[str, subprocess.Popen[bytes]] = {}
    try:
        for svc, port in SERVICES.items():
            env = {**os.environ, **common}
            if svc != "api-gateway":
                env["DATABASE_URL"] = f"sqlite:///{(DATA / (svc + '.db')).as_posix()}"
            if svc == "auth-service":
                env |= {
                    "ADMIN_BOOTSTRAP_EMAIL": ADMIN_EMAIL,
                    "ADMIN_BOOTSTRAP_PASSWORD": ADMIN_PASSWORD,
                    "DEMO_BOOTSTRAP_EMAIL": DEMO_EMAIL,
                    "DEMO_BOOTSTRAP_PASSWORD": DEMO_PASSWORD,
                }
            if svc == "catalog-service":
                env["SEED_DEMO_PRODUCTS"] = "true"
            if svc == "payment-service":
                env["PAYMENT_ALLOW_SIMULATED_FAILURE"] = "true"
            if svc == "assistant-service":
                env.setdefault("LLM_PROVIDER", llm)
            log = open(DATA / f"{svc}.log", "ab")  # noqa: SIM115 - closed with the process
            procs[svc] = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    "app.main:create_app",
                    "--factory",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(port),
                ],
                cwd=ROOT / "backend" / "services" / svc,
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
            )

        for svc in SERVICES:
            for _ in range(80):
                if procs[svc].poll() is not None:
                    print(f"FAIL {svc} exited (see {DATA / (svc + '.log')})")
                    return 1
                try:
                    if httpx.get(f"{url(svc)}/health", timeout=1).status_code == 200:
                        print(f"ok   {svc:30} {url(svc)}")
                        break
                except httpx.HTTPError:
                    pass
                time.sleep(0.25)
            else:
                print(f"FAIL {svc} not healthy (see {DATA / (svc + '.log')})")
                return 1

        print("\nBackend up. Gateway: http://localhost:8080   Logs: .localdev/*.log")
        print(f"Admin login: {ADMIN_EMAIL} / {ADMIN_PASSWORD}")
        print(f"Demo client: {DEMO_EMAIL} / {DEMO_PASSWORD}")
        print(f"Assistant LLM_PROVIDER={os.environ.get('LLM_PROVIDER', llm)}")
        print("Events are in-memory per process (no RabbitMQ). Ctrl+C to stop.", flush=True)
        while all(p.poll() is None for p in procs.values()):
            time.sleep(1)
        dead = [s for s, p in procs.items() if p.poll() is not None]
        print(f"FAIL stopped unexpectedly: {', '.join(dead)} (see .localdev/*.log)")
        return 1
    except KeyboardInterrupt:
        return 0
    finally:
        for p in procs.values():
            if p.poll() is None:
                p.send_signal(signal.SIGTERM)
        for p in procs.values():
            try:
                p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                p.kill()


if __name__ == "__main__":
    raise SystemExit(main())
