from __future__ import annotations

from fastapi.testclient import TestClient

from suraksha_common.security import Role
from suraksha_common.testing import auth_header
from tests.conftest import HEALTH_ID, INACTIVE_ID, MOTOR_ID, FakeCatalog

URL = "/api/v1/quotes"
REQ = {
    "product_id": HEALTH_ID,
    "age": 35,
    "sum_insured": "500000",
    "term_years": 1,
    "smoker": True,
    "riders": ["CRITICAL_ILLNESS"],
}


def test_calc_01_anonymous_quote(client: TestClient) -> None:
    r = client.post(URL, json=REQ)
    assert r.status_code == 201
    q = r.json()
    assert q["total_payable"] == "2360.00"
    assert q["gst"] == "360.00"
    assert q["user_id"] is None
    assert q["product_name"] == "Health Plan"


def test_calc_01_quote_owned_by_client(client: TestClient) -> None:
    r = client.post(URL, json=REQ, headers=auth_header(Role.CLIENT, "user-1"))
    assert r.json()["user_id"] == "user-1"


def test_calc_02_product_rules(client: TestClient) -> None:
    cases = [
        ({"product_id": "unknown"}, 404, "PRODUCT_NOT_FOUND"),
        ({"product_id": INACTIVE_ID}, 404, "PRODUCT_NOT_FOUND"),
        ({"age": 70}, 400, "AGE_OUT_OF_RANGE"),
        ({"term_years": 5}, 400, "TERM_NOT_ALLOWED"),
        ({"product_id": MOTOR_ID}, 400, "RIDER_NOT_ALLOWED"),
        ({"riders": ["CRITICAL_ILLNESS", "CRITICAL_ILLNESS"]}, 422, "VALIDATION_ERROR"),
        ({"riders": ["UNKNOWN"]}, 422, "VALIDATION_ERROR"),
        ({"sum_insured": "-5"}, 422, "VALIDATION_ERROR"),
    ]
    for override, status, code in cases:
        r = client.post(URL, json={**REQ, **override})
        assert r.status_code == status, override
        assert r.json()["error"]["code"] == code, override


def test_calc_03_quote_visibility(client: TestClient) -> None:
    owned = client.post(URL, json=REQ, headers=auth_header(Role.CLIENT, "owner")).json()["id"]
    anon = client.post(URL, json=REQ).json()["id"]
    assert client.get(f"{URL}/{owned}").status_code == 401
    assert (
        client.get(f"{URL}/{owned}", headers=auth_header(Role.CLIENT, "owner")).status_code == 200
    )
    assert (
        client.get(f"{URL}/{owned}", headers=auth_header(Role.CLIENT, "other")).status_code == 404
    )
    assert client.get(f"{URL}/{owned}", headers=auth_header(Role.ADMIN)).status_code == 200
    assert client.get(f"{URL}/{owned}", headers=auth_header(Role.SERVICE, "svc")).status_code == 200
    assert (
        client.get(f"{URL}/{anon}", headers=auth_header(Role.CLIENT, "anyone")).status_code == 200
    )
    assert client.get(f"{URL}/nope", headers=auth_header(Role.ADMIN)).status_code == 404


def test_calc_04_catalog_down(client: TestClient, catalog: FakeCatalog) -> None:
    catalog.down = True
    r = client.post(URL, json=REQ)
    assert r.status_code == 503
    assert r.json()["error"]["code"] == "UPSTREAM_UNAVAILABLE"
