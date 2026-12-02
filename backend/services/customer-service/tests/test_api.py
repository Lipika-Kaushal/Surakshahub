from __future__ import annotations

from fastapi.testclient import TestClient

from suraksha_common.events import InMemoryEventBus
from suraksha_common.security import Role
from suraksha_common.testing import auth_header

URL = "/api/v1/customers"
ME = auth_header(Role.CLIENT, "u1", "u1@example.com")
REG = {
    "user_id": "u1",
    "email": "u1@example.com",
    "full_name": "Asha Rao",
    "phone": "9876543210",
    "role": "CLIENT",
}


def test_cust_01_profile_created_from_event_idempotently(
    client: TestClient, bus: InMemoryEventBus
) -> None:
    event = bus.inject("user.registered", REG, producer="auth-service")
    bus.deliver(event)
    profile = client.get(f"{URL}/me", headers=ME).json()
    assert profile["full_name"] == "Asha Rao"
    assert client.get(URL, headers=auth_header(Role.ADMIN)).json()["total"] == 1
    bus.inject("user.registered", {**REG, "user_id": "adm", "role": "ADMIN"})
    assert client.get(URL, headers=auth_header(Role.ADMIN)).json()["total"] == 1


def test_cust_02_profile_created_lazily(client: TestClient) -> None:
    r = client.get(f"{URL}/me", headers=ME)
    assert r.status_code == 200
    assert r.json()["email"] == "u1@example.com"
    assert client.get(f"{URL}/me").status_code == 401
    assert client.get(f"{URL}/me", headers=auth_header(Role.ADMIN)).status_code == 403


def test_cust_03_update_profile(client: TestClient) -> None:
    body = {
        "full_name": "Asha R",
        "phone": "+919876543210",
        "date_of_birth": "1990-05-01",
        "city": "Pune",
        "smoker": False,
    }
    r = client.put(f"{URL}/me", json=body, headers=ME)
    assert r.status_code == 200
    assert r.json()["city"] == "Pune"
    for bad in ({"date_of_birth": "2015-01-01"}, {"phone": "abc"}, {"email": "x@y.z"}):
        assert client.put(f"{URL}/me", json={**body, **bad}, headers=ME).status_code == 422


def test_cust_04_nominees(client: TestClient) -> None:
    n = {"name": "Ravi Rao", "relationship": "SPOUSE", "share_percent": 60}
    first = client.post(f"{URL}/me/nominees", json=n, headers=ME)
    assert first.status_code == 201
    over = client.post(f"{URL}/me/nominees", json={**n, "share_percent": 50}, headers=ME)
    assert over.json()["error"]["code"] == "NOMINEE_SHARE_EXCEEDED"
    for _ in range(4):
        r = client.post(f"{URL}/me/nominees", json={**n, "share_percent": 10}, headers=ME)
        assert r.status_code == 201
    limit = client.post(f"{URL}/me/nominees", json={**n, "share_percent": 1}, headers=ME)
    assert limit.json()["error"]["code"] == "NOMINEE_LIMIT"
    nid = first.json()["id"]
    other = auth_header(Role.CLIENT, "u2")
    assert client.delete(f"{URL}/me/nominees/{nid}", headers=other).status_code == 404
    assert client.delete(f"{URL}/me/nominees/{nid}", headers=ME).status_code == 204
    assert len(client.get(f"{URL}/me/nominees", headers=ME).json()) == 4


def test_cust_05_admin_list_forbidden_for_client(client: TestClient) -> None:
    assert client.get(URL, headers=ME).status_code == 403
