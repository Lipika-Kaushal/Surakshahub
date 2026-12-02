#!/usr/bin/env python3
"""Architecture guardrail checks (fails CI on violations of architecture/skill.md §6).

Checks:
  1. Every service has the mandatory files (spec, contract, CLAUDE.md, Dockerfile, tests...).
  2. Only approved synchronous edges exist (ServiceClient base URLs per service).
  3. Services never import another service's code or use raw SQL / `requests`.
  4. Every published/consumed event type is documented in docs/event-catalog.md.
  5. Runtime dependencies are on the approved allow-list (backend + frontend).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVICES = ROOT / "backend" / "services"

APPROVED_SYNC_EDGES: dict[str, set[str]] = {
    "premium-calculation-service": {"catalog_url"},
    "policy-service": {"catalog_url", "calculation_url"},
    "payment-service": {"policy_url"},
    # ADR-0002
    "assistant-service": {"catalog_url", "policy_url", "calculation_url"},
}
APPROVED_PY_DEPS = {"uvicorn", "psycopg", "bcrypt", "email-validator", "anthropic"}  # ADR-0002
APPROVED_NPM_DEPS = {"react", "react-dom", "react-router"}
MANDATORY = [
    "CLAUDE.md",
    "Dockerfile",
    "requirements.txt",
    "pyproject.toml",
    "app/main.py",
    "app/config.py",
    "tests/conftest.py",
    "tests/test_contract.py",
]
SERVICE_NAMES = sorted(p.name for p in SERVICES.iterdir() if p.is_dir())


def check() -> list[str]:
    errors: list[str] = []
    catalog = (ROOT / "docs" / "event-catalog.md").read_text()
    documented_events = set(re.findall(r"`([a-z]+\.[a-z.]+)`", catalog))

    for svc in SERVICE_NAMES:
        base = SERVICES / svc
        for rel in MANDATORY:
            if not (base / rel).exists():
                errors.append(f"{svc}: missing {rel}")
        if not (ROOT / "specs" / f"{svc}.spec.md").exists():
            errors.append(f"{svc}: missing specs/{svc}.spec.md")
        if not (ROOT / "contracts" / "openapi" / f"{svc}.json").exists():
            errors.append(f"{svc}: missing contracts/openapi/{svc}.json")

        source = "\n".join(p.read_text() for p in (base / "app").rglob("*.py"))
        # 2. sync edges
        if svc != "api-gateway":
            used = set(re.findall(r"base_url=settings\.(\w+_url)", source))
            allowed = APPROVED_SYNC_EDGES.get(svc, set())
            for edge in sorted(used - allowed):
                errors.append(f"{svc}: unapproved sync edge via settings.{edge}")
        # 3. isolation
        for other in SERVICE_NAMES:
            if other != svc and re.search(rf"services[/.]{re.escape(other)}", source):
                errors.append(f"{svc}: references code of {other}")
        if re.search(r"^\s*import requests|^\s*from requests", source, re.M):
            errors.append(f"{svc}: uses `requests` (use suraksha_common.http.ServiceClient)")
        if re.search(r"\btext\(\s*[f]?['\"]", source):
            errors.append(f"{svc}: raw SQL text() found; use SQLAlchemy expressions")
        # 4. events
        published = set(re.findall(r"\.publish\(\s*\"([a-z.]+)\"", source))
        consumed = set(re.findall(r"\"([a-z]+\.[a-z.]+)\":\s*\w*service", source))
        for ev in sorted((published | consumed) - documented_events):
            errors.append(f"{svc}: event `{ev}` not in docs/event-catalog.md")
        # 5. deps
        for raw in (base / "requirements.txt").read_text().splitlines():
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            name = re.split(r"[\[=<>~ ]", line, maxsplit=1)[0].lower()
            if name not in APPROVED_PY_DEPS:
                errors.append(f"{svc}: dependency '{name}' is not approved")

    pkg = json.loads((ROOT / "frontend" / "package.json").read_text())
    for dep in pkg.get("dependencies", {}):
        if dep not in APPROVED_NPM_DEPS:
            errors.append(f"frontend: runtime dependency '{dep}' is not approved")
    return errors


def main() -> int:
    errors = check()
    if errors:
        print("Architecture check FAILED:")
        for e in errors:
            print(f"  - {e}")
        return 1
    print(f"Architecture check passed ({len(SERVICE_NAMES)} services).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
