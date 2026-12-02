"""Provider contract test: the live OpenAPI must equal the committed contract."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

CONTRACT = (
    Path(__file__).resolve().parents[4] / "contracts" / "openapi" / "notification-service.json"
)


def test_openapi_matches_committed_contract(client: TestClient) -> None:
    current = client.get("/openapi.json").json()
    committed = json.loads(CONTRACT.read_text())
    assert current == committed, "API drifted from contract: run scripts/export_contracts.py"
