from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from suraksha_common.events import InMemoryEventBus
from suraksha_common.security import Role
from suraksha_common.testing import auth_header
from tests.conftest import USER, FakePolicies

URL = "/api/v1/payments"
ME = auth_header(Role.CLIENT, USER)


def pay(
    client: TestClient, policy_id: str = "pol-1", key: str | None = "key-00000001", **body: Any
) -> Any:
    headers = dict(ME)
    if key is not None:
        headers["Idempotency-Key"] = key
    return client.post(URL, json={"policy_id": policy_id, "method": "UPI", **body}, headers=headers)


def test_pay_01_success_amount_from_policy(client: TestClient, bus: InMemoryEventBus) -> None:
    r = pay(client)
    assert r.status_code == 201
    p = r.json()
    assert p["status"] == "SUCCESS"
    assert p["amount"] == "1770.00"
    assert p["gateway_reference"].startswith("MOCK-UPI-")
    ev = bus.of_type("payment.completed")
    assert len(ev) == 1
    assert ev[0].data["amount"] == "1770.00"


def test_pay_01_client_cannot_supply_amount(client: TestClient) -> None:
    assert pay(client, amount="1.00").status_code == 422


def test_pay_01_rules(client: TestClient) -> None:
    missing = pay(client, key=None)
    assert missing.status_code == 400
    assert missing.json()["error"]["code"] == "IDEMPOTENCY_KEY_REQUIRED"
    assert pay(client, key="short").status_code == 400
    assert pay(client, "pol-other", key="key-other-1").status_code == 404
    assert pay(client, "nope", key="key-nope-01").status_code == 404
    active = pay(client, "pol-active", key="key-active-1")
    assert active.status_code == 409
    assert active.json()["error"]["code"] == "INVALID_STATE"
    admin = client.post(
        URL,
        json={"policy_id": "pol-1", "method": "UPI"},
        headers={**auth_header(Role.ADMIN), "Idempotency-Key": "key-admin-01"},
    )
    assert admin.status_code == 403


def test_pay_02_idempotent_replay(client: TestClient, bus: InMemoryEventBus) -> None:
    first = pay(client)
    replay = pay(client)
    assert replay.status_code == 200
    assert replay.json()["id"] == first.json()["id"]
    assert len(bus.of_type("payment.completed")) == 1
    second = pay(client, key="key-00000002")
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "ALREADY_PAID"


def test_pay_01_simulated_failure(client: TestClient, bus: InMemoryEventBus) -> None:
    r = pay(client, "pol-2", key="key-fail-0001", simulate_failure=True)
    assert r.json()["status"] == "FAILED"
    assert bus.of_type("payment.failed")[0].data["reason"] == "DECLINED_BY_GATEWAY"
    retry = pay(client, "pol-2", key="key-fail-0002")
    assert retry.json()["status"] == "SUCCESS"


def test_pay_03_lists(client: TestClient) -> None:
    pay(client)
    assert client.get(f"{URL}/mine", headers=ME).json()["total"] == 1
    other = auth_header(Role.CLIENT, "x")
    assert client.get(f"{URL}/mine", headers=other).json()["total"] == 0
    assert client.get(URL, headers=ME).status_code == 403
    assert client.get(URL, headers=auth_header(Role.ADMIN)).json()["total"] == 1


def test_pay_04_policy_service_down(client: TestClient, policies: FakePolicies) -> None:
    policies.down = True
    r = pay(client)
    assert r.status_code == 503
    policies.down = False
    assert client.get(f"{URL}/mine", headers=ME).json()["total"] == 0
