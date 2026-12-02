from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from suraksha_common.testing import assert_matches_contract
from tests.conftest import FakePolicies

CONTRACTS = Path(__file__).resolve().parents[4] / "contracts" / "openapi"


def test_openapi_matches_committed_contract(client: TestClient) -> None:
    committed = json.loads((CONTRACTS / "payment-service.json").read_text())
    assert client.get("/openapi.json").json() == committed, "run scripts/export_contracts.py"


def test_fake_policies_match_policy_contract() -> None:
    for policy in FakePolicies().policies.values():
        assert_matches_contract(str(CONTRACTS / "policy-service.json"), "PolicyOut", policy)
