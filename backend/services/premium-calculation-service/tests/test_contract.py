"""Provider drift test + consumer test against catalog-service's committed contract."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from suraksha_common.testing import assert_matches_contract
from tests.conftest import FakeCatalog

CONTRACTS = Path(__file__).resolve().parents[4] / "contracts" / "openapi"


def test_openapi_matches_committed_contract(client: TestClient) -> None:
    committed = json.loads((CONTRACTS / "premium-calculation-service.json").read_text())
    assert client.get("/openapi.json").json() == committed, "run scripts/export_contracts.py"


def test_fake_catalog_payloads_match_catalog_contract() -> None:
    for payload in FakeCatalog().products.values():
        assert_matches_contract(str(CONTRACTS / "catalog-service.json"), "ProductOut", payload)
