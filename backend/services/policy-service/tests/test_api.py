from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from fastapi.testclient import TestClient

from app.service import add_years
from suraksha_common.events import InMemoryEventBus
from suraksha_common.security import Role
from suraksha_common.testing import auth_header
from tests.conftest import USER, FakeCatalog

URL = "/api/v1/policies"
ME = auth_header(Role.CLIENT, USER)
OTHER = auth_header(Role.CLIENT, "intruder")
ADMIN = auth_header(Role.ADMIN)


def buy(client: TestClient, quote_id: str = "q-own", headers: dict[str, str] = ME) -> Any:
    return client.post(URL, json={"quote_id": quote_id}, headers=headers)


def pay(bus: InMemoryEventBus, policy_id: str, amount: str = "1770.00", **kw: Any) -> Any:
    data = {
        "payment_id": "p1",
        "policy_id": policy_id,
        "user_id": USER,
        "amount": amount,
        "method": "UPI",
        **kw,
    }
    return bus.inject("payment.completed", data, producer="payment-service")


def test_pol_01_purchase_uses_quote_premium(client: TestClient, bus: InMemoryEventBus) -> None:
    r = buy(client)
    assert r.status_code == 201
    p = r.json()
    assert p["status"] == "PENDING_PAYMENT"
    assert p["premium_amount"] == "1770.00"
    assert p["product_name"] == "Suraksha Health"
    assert p["policy_number"] is None
    assert bus.of_type("policy.created")[0].data["policy_id"] == p["id"]


def test_pol_01_rules(client: TestClient, catalog: FakeCatalog) -> None:
    assert buy(client, "q-anon").status_code == 201
    assert buy(client, "q-other").json()["error"]["code"] == "QUOTE_NOT_FOUND"
    assert buy(client, "missing").status_code == 404
    expired = buy(client, "q-expired")
    assert expired.status_code == 400
    assert expired.json()["error"]["code"] == "QUOTE_EXPIRED"
    assert buy(client).status_code == 201
    again = buy(client)
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "QUOTE_ALREADY_USED"
    assert buy(client, headers=ADMIN).status_code == 403
    assert client.post(URL, json={"quote_id": "q-own"}).status_code == 401
    assert (
        client.post(URL, json={"quote_id": "x", "premium_amount": "1"}, headers=ME).status_code
        == 422
    )


def test_pol_01_product_withdrawn(client: TestClient, catalog: FakeCatalog) -> None:
    catalog.product = None
    assert buy(client).json()["error"]["code"] == "PRODUCT_UNAVAILABLE"


def test_pol_02_visibility(client: TestClient) -> None:
    pid = buy(client).json()["id"]
    assert client.get(f"{URL}/{pid}", headers=ME).status_code == 200
    assert client.get(f"{URL}/{pid}", headers=OTHER).status_code == 404
    assert client.get(f"{URL}/{pid}", headers=ADMIN).status_code == 200
    assert (
        client.get(f"{URL}/{pid}", headers=auth_header(Role.SERVICE, "payment-service")).status_code
        == 200
    )
    assert client.get(f"{URL}/mine", headers=ME).json()["total"] == 1
    assert client.get(f"{URL}/mine", headers=OTHER).json()["total"] == 0
    assert client.get(f"{URL}/mine", headers=ADMIN).status_code == 403


def test_pol_03_activation_on_payment(client: TestClient, bus: InMemoryEventBus) -> None:
    pid = buy(client).json()["id"]
    event = pay(bus, pid)
    p = client.get(f"{URL}/{pid}", headers=ME).json()
    assert p["status"] == "ACTIVE"
    assert p["policy_number"].startswith("SH-")
    start = date.fromisoformat(p["start_date"])
    assert date.fromisoformat(p["end_date"]) == add_years(start, 2) - timedelta(days=1)
    issued = bus.of_type("policy.issued")
    assert len(issued) == 1
    bus.deliver(event)  # duplicate delivery -> no second issuance
    assert len(bus.of_type("policy.issued")) == 1


def test_pol_03_amount_mismatch_does_not_activate(
    client: TestClient, bus: InMemoryEventBus
) -> None:
    pid = buy(client).json()["id"]
    pay(bus, pid, amount="1.00")
    assert client.get(f"{URL}/{pid}", headers=ME).json()["status"] == "PENDING_PAYMENT"
    pay(bus, pid, user_id="intruder")
    assert client.get(f"{URL}/{pid}", headers=ME).json()["status"] == "PENDING_PAYMENT"
    pay(bus, "unknown-policy")
    assert bus.of_type("policy.issued") == []


def test_pol_04_payment_failed_keeps_pending(client: TestClient, bus: InMemoryEventBus) -> None:
    pid = buy(client).json()["id"]
    data = {
        "payment_id": "p",
        "policy_id": pid,
        "user_id": USER,
        "amount": "1770.00",
        "method": "CARD",
        "reason": "DECLINED",
    }
    ev = bus.inject("payment.failed", data)
    bus.deliver(ev)
    assert client.get(f"{URL}/{pid}", headers=ME).json()["status"] == "PENDING_PAYMENT"


def test_pol_05_cancel(client: TestClient, bus: InMemoryEventBus) -> None:
    pid = buy(client).json()["id"]
    assert client.post(f"{URL}/{pid}/cancel", headers=OTHER).status_code == 404
    r = client.post(f"{URL}/{pid}/cancel", headers=ME)
    assert r.json()["status"] == "CANCELLED"
    assert bus.of_type("policy.cancelled")[0].data["cancelled_by"] == "CLIENT"
    again = client.post(f"{URL}/{pid}/cancel", headers=ADMIN)
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "INVALID_STATE"


def test_pol_06_admin_list(client: TestClient, bus: InMemoryEventBus) -> None:
    pid = buy(client).json()["id"]
    buy(client, "q-anon")
    pay(bus, pid)
    assert client.get(URL, headers=ME).status_code == 403
    assert client.get(URL, headers=ADMIN).json()["total"] == 2
    active = client.get(URL, params={"status": "ACTIVE"}, headers=ADMIN).json()
    assert [p["id"] for p in active["items"]] == [pid]


def test_add_years_leap_day() -> None:
    assert add_years(date(2028, 2, 29), 1) == date(2029, 2, 28)
