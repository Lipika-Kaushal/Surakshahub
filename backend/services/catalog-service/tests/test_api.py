from __future__ import annotations

from fastapi.testclient import TestClient

from suraksha_common.events import InMemoryEventBus
from tests.conftest import ADMIN, CLIENT, NEW_PRODUCT

BASE = "/api/v1/catalog/products"


def test_cat_06_seed_and_cat_01_browse_public(client: TestClient) -> None:
    r = client.get(BASE)
    assert r.status_code == 200
    assert r.json()["total"] == 4
    health = client.get(BASE, params={"category": "HEALTH"}).json()
    assert [p["category"] for p in health["items"]] == ["HEALTH"]
    assert client.get(BASE, params={"category": "PET"}).status_code == 422


def test_cat_03_create_admin_only(client: TestClient, bus: InMemoryEventBus) -> None:
    assert client.post(BASE, json=NEW_PRODUCT).status_code == 401
    assert client.post(BASE, json=NEW_PRODUCT, headers=CLIENT).status_code == 403
    r = client.post(BASE, json=NEW_PRODUCT, headers=ADMIN)
    assert r.status_code == 201
    body = r.json()
    assert body["allowed_terms"] == [1, 3]
    assert body["base_rate_per_thousand"] == "2.5"
    assert bus.of_type("catalog.plan.changed")[-1].data["action"] == "CREATED"
    dup = client.post(BASE, json=NEW_PRODUCT, headers=ADMIN)
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "PRODUCT_CODE_TAKEN"


def test_cat_03_validation(client: TestClient) -> None:
    bad = [
        {**NEW_PRODUCT, "code": "bad code"},
        {**NEW_PRODUCT, "min_sum_insured": "2000000"},
        {**NEW_PRODUCT, "min_age": 70},
        {**NEW_PRODUCT, "allowed_terms": [0]},
        {**NEW_PRODUCT, "base_rate_per_thousand": "0"},
        {**NEW_PRODUCT, "unexpected": True},
    ]
    for payload in bad:
        assert client.post(BASE, json=payload, headers=ADMIN).status_code == 422, payload


def test_cat_02_04_05_update_get_deactivate(client: TestClient, bus: InMemoryEventBus) -> None:
    pid = client.post(BASE, json=NEW_PRODUCT, headers=ADMIN).json()["id"]
    r = client.put(f"{BASE}/{pid}", json={"name": "Renamed Health"}, headers=ADMIN)
    assert r.status_code == 200
    assert r.json()["name"] == "Renamed Health"
    bad = client.put(f"{BASE}/{pid}", json={"min_age": 90}, headers=ADMIN)
    assert bad.status_code == 422
    assert client.put(f"{BASE}/{pid}", json={"name": "X yz"}, headers=CLIENT).status_code == 403
    assert client.get(f"{BASE}/{pid}").status_code == 200

    assert client.delete(f"{BASE}/{pid}", headers=CLIENT).status_code == 403
    assert client.delete(f"{BASE}/{pid}", headers=ADMIN).status_code == 204
    assert bus.of_type("catalog.plan.changed")[-1].data["action"] == "DEACTIVATED"
    gone = client.get(f"{BASE}/{pid}")
    assert gone.status_code == 404
    assert gone.json()["error"]["code"] == "PRODUCT_NOT_FOUND"
    assert client.get(f"{BASE}/{pid}", headers=ADMIN).json()["is_active"] is False
    all_admin = client.get(BASE, params={"include_inactive": True}, headers=ADMIN).json()
    all_client = client.get(BASE, params={"include_inactive": True}, headers=CLIENT).json()
    assert all_admin["total"] == all_client["total"] + 1

    reactivated = client.put(f"{BASE}/{pid}", json={"is_active": True}, headers=ADMIN)
    assert reactivated.json()["is_active"] is True


def test_unknown_product_404(client: TestClient) -> None:
    assert client.get(f"{BASE}/does-not-exist").status_code == 404
    assert client.put(f"{BASE}/nope", json={"name": "abc"}, headers=ADMIN).status_code == 404
    assert client.delete(f"{BASE}/nope", headers=ADMIN).status_code == 404
