from __future__ import annotations

from fastapi.testclient import TestClient

from suraksha_common.events import InMemoryEventBus
from suraksha_common.security import Role
from suraksha_common.testing import auth_header

ADMIN = auth_header(Role.ADMIN)


def feed(bus: InMemoryEventBus) -> None:
    bus.inject("user.registered", {"user_id": "u1", "role": "CLIENT"}, producer="auth-service")
    bus.inject("policy.created", {"policy_id": "p1", "user_id": "u1"}, producer="policy-service")
    for amount in ("1770.00", "2360.50"):
        ev = bus.inject("payment.completed", {"amount": amount, "user_id": "u1"})
        bus.deliver(ev)  # duplicate must not double-count
    bus.inject("payment.failed", {"amount": "10.00", "user_id": "u1"})
    bus.inject("policy.issued", {"policy_id": "p1", "user_id": "u1"})
    bus.inject("policy.cancelled", {"policy_id": "p1", "user_id": "u1"})


def test_adm_01_02_dashboard(client: TestClient, bus: InMemoryEventBus) -> None:
    empty = client.get("/api/v1/admin/dashboard", headers=ADMIN).json()
    assert empty["premium_collected"] == "0.00"
    assert empty["last_event_at"] is None
    feed(bus)
    d = client.get("/api/v1/admin/dashboard", headers=ADMIN).json()
    assert d["users_registered"] == 1
    assert d["payments_completed"] == 2
    assert d["payments_failed"] == 1
    assert d["policies_issued"] == 1
    assert d["policies_cancelled"] == 1
    assert d["premium_collected"] == "4130.50"


def test_adm_02_03_rbac(client: TestClient) -> None:
    for path in ("/api/v1/admin/dashboard", "/api/v1/admin/audit-events"):
        assert client.get(path).status_code == 401
        assert client.get(path, headers=auth_header(Role.CLIENT)).status_code == 403


def test_adm_03_audit_log(client: TestClient, bus: InMemoryEventBus) -> None:
    feed(bus)
    page = client.get("/api/v1/admin/audit-events", headers=ADMIN).json()
    assert page["total"] == 7
    only = client.get(
        "/api/v1/admin/audit-events", params={"event_type": "payment.failed"}, headers=ADMIN
    ).json()
    assert only["total"] == 1
    assert only["items"][0]["producer"] == "test"
