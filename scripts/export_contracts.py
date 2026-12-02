#!/usr/bin/env python3
"""Export each service's OpenAPI document to contracts/openapi/<service>.json.

Usage:
    python scripts/export_contracts.py              # export all services
    python scripts/export_contracts.py policy-service
    python scripts/export_contracts.py --check      # exit 1 if any committed contract is stale

Each service is loaded in its own subprocess (every service's package is named `app`).
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVICES = ROOT / "backend" / "services"
OUT = ROOT / "contracts" / "openapi"

SNIPPET = """
import json, sys
from app.config import Settings
from app.main import create_app
from suraksha_common.testing import settings_kwargs
app = create_app(Settings(**settings_kwargs(sys.argv[1])))
print(json.dumps(app.openapi(), indent=2, sort_keys=True))
"""


def export(service: str) -> str:
    result = subprocess.run(
        [sys.executable, "-c", SNIPPET, service],
        cwd=SERVICES / service,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        sys.stderr.write(result.stderr)
        raise SystemExit(f"failed to export {service}")
    return json.dumps(json.loads(result.stdout), indent=2, sort_keys=True) + "\n"


def main(argv: list[str]) -> int:
    check = "--check" in argv
    names = [a for a in argv if not a.startswith("--")] or sorted(
        p.name for p in SERVICES.iterdir() if (p / "app" / "main.py").exists()
    )
    OUT.mkdir(parents=True, exist_ok=True)
    stale = []
    for name in names:
        doc = export(name)
        target = OUT / f"{name}.json"
        if check:
            if not target.exists() or target.read_text() != doc:
                stale.append(name)
        else:
            target.write_text(doc)
            print(f"wrote {target.relative_to(ROOT)}")
    if stale:
        print("Stale contracts (run scripts/export_contracts.py):", ", ".join(stale))
        return 1
    if check:
        print(f"contracts up to date ({len(names)} services)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
