"""Provider drift test + consumer tests against catalog, policy and calc committed contracts."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from fastapi.testclient import TestClient

from suraksha_common.testing import assert_matches_contract
from tests.conftest import OPTIMA, USER, FakeCatalog, make_policy, make_quote

CONTRACTS = Path(__file__).resolve().parents[4] / "contracts" / "openapi"


def test_openapi_matches_committed_contract(client: TestClient) -> None:
    committed = json.loads((CONTRACTS / "assistant-service.json").read_text())
    assert client.get("/openapi.json").json() == committed, "run scripts/export_contracts.py"


def test_fake_products_match_catalog_contract() -> None:
    for product in FakeCatalog().products.values():
        assert_matches_contract(str(CONTRACTS / "catalog-service.json"), "ProductOut", product)


def test_fake_policy_matches_policy_contract() -> None:
    policy = make_policy("p1", USER, datetime.now(UTC))
    assert_matches_contract(str(CONTRACTS / "policy-service.json"), "PolicyOut", policy)


def test_fake_quote_matches_calc_contract() -> None:
    quote = make_quote({"product_id": OPTIMA, "age": 40, "term_years": 1, "smoker": False})
    assert_matches_contract(str(CONTRACTS / "premium-calculation-service.json"), "QuoteOut", quote)
