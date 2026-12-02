"""Provider drift test + consumer tests against calc and catalog committed contracts."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from suraksha_common.testing import assert_matches_contract
from tests.conftest import PRODUCT, FakeQuotes

CONTRACTS = Path(__file__).resolve().parents[4] / "contracts" / "openapi"


def test_openapi_matches_committed_contract(client: TestClient) -> None:
    committed = json.loads((CONTRACTS / "policy-service.json").read_text())
    assert client.get("/openapi.json").json() == committed, "run scripts/export_contracts.py"


def test_fake_quotes_match_calc_contract() -> None:
    path = str(CONTRACTS / "premium-calculation-service.json")
    for quote in FakeQuotes().quotes.values():
        assert_matches_contract(path, "QuoteOut", quote)


def test_fake_product_matches_catalog_contract() -> None:
    assert_matches_contract(str(CONTRACTS / "catalog-service.json"), "ProductOut", PRODUCT)
