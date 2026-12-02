from __future__ import annotations

from fastapi.testclient import TestClient

from suraksha_common.events import InMemoryEventBus
from suraksha_common.security import Role
from suraksha_common.testing import auth_header

URL = "/api/v1/notifications"
ME = auth_header(Role.CLIENT, "u1")

EVENTS = {
    "user.registered": {
        "user_id": "u1",
        "email": "a@example.com",
        "full_name": "Asha",
        "phone": "9876543210",
        "role": "CLIENT",
    },
    "payment.completed": {
        "payment_id": "p",
        "policy_id": "pol",
        "user_id": "u1",
        "amount": "1770.00",
        "method": "UPI",
    },
    "payment.failed": {
        "payment_id": "p",
        "policy_id": "pol",
        "user_id": "u1",
        "amount": "1770.00",
        "method": "CARD",
        "reason": "DECLINED",
    },
    "policy.issued": {
        "policy_id": "pol-123456789",
        "policy_number": "SH-2026-ABCDEF12",
        "user_id": "u1",
        "product_name": "Health",
        "premium_amount": "1770.00",
        "start_date": "2026-12-01",
        "end_date": "2027-11-30",
    },
    "policy.cancelled": {"policy_id": "pol-123456789", "user_id": "u1", "cancelled_by": "CLIENT"},
}


def test_notif_01_each_event_creates_one_notification(
    client: TestClient, bus: InMemoryEventBus
) -> None:
    for event_type, data in EVENTS.items():
        ev = bus.inject(event_type, data)
        bus.deliver(ev)  # duplicate delivery must not duplicate
    page = client.get(f"{URL}/mine", headers=ME).json()
    assert page["total"] == 5
    assert page["unread"] == 5
    titles = {n["title"] for n in page["items"]}
    assert "Your policy is active" in titles
    issued = next(n for n in page["items"] if n["event_type"] == "policy.issued")
    assert "SH-2026-ABCDEF12" in issued["body"]


def test_notif_01_unknown_events_ignored(client: TestClient, bus: InMemoryEventBus) -> None:
    bus.inject("catalog.plan.changed", {"product_id": "x", "code": "Y", "action": "CREATED"})
    assert client.get(f"{URL}/mine", headers=ME).json()["total"] == 0


def test_notif_02_03_isolation_and_mark_read(client: TestClient, bus: InMemoryEventBus) -> None:
    bus.inject("payment.completed", EVENTS["payment.completed"])
    nid = client.get(f"{URL}/mine", headers=ME).json()["items"][0]["id"]
    other = auth_header(Role.CLIENT, "u2")
    assert client.get(f"{URL}/mine", headers=other).json()["total"] == 0
    assert client.post(f"{URL}/{nid}/read", headers=other).status_code == 404
    r = client.post(f"{URL}/{nid}/read", headers=ME)
    assert r.json()["is_read"] is True
    assert client.get(f"{URL}/mine", headers=ME).json()["unread"] == 0
    assert client.get(f"{URL}/mine").status_code == 401
