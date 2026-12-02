#!/usr/bin/env python3
"""Self-test for .claude/hooks guards: they must block what they promise to block."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

HOOKS = Path(__file__).resolve().parents[1] / ".claude" / "hooks"
SKIP_MARK = "@pytest.mark." + "skip"  # split so this file doesn't trip the guard itself

CASES: list[tuple[str, dict[str, object], int]] = [
    ("guard_files.py", {"tool_input": {"file_path": "/r/.env", "content": "X=1"}}, 2),
    ("guard_files.py", {"tool_input": {"file_path": "/r/.env.example", "content": "X=1"}}, 0),
    (
        "guard_files.py",
        {
            "tool_input": {
                "file_path": "/r/app/c.py",
                "content": 'JWT_SECRET = "abcdefghijklmnop123"',
            }
        },
        2,
    ),
    (
        "guard_files.py",
        {
            "tool_input": {
                "file_path": "/r/tests/test_a.py",
                "content": SKIP_MARK + "\ndef test(): ...",
            }
        },
        2,
    ),
    ("guard_files.py", {"tool_input": {"file_path": "/r/app/ok.py", "content": "x = 1"}}, 0),
    ("guard_bash.py", {"tool_input": {"command": "git commit --no-verify -m x"}}, 2),
    ("guard_bash.py", {"tool_input": {"command": "snyk ignore --id=SNYK-1"}}, 2),
    ("guard_bash.py", {"tool_input": {"command": "pytest -k 'not slow'"}}, 2),
    (
        "guard_bash.py",
        {"tool_input": {"command": "gh workflow run deploy --ref main -f env=production"}},
        2,
    ),
    ("guard_bash.py", {"tool_input": {"command": "pytest -q"}}, 0),
]


def main() -> int:
    failures = 0
    for hook, payload, expected in CASES:
        proc = subprocess.run(
            [sys.executable, str(HOOKS / hook)],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            check=False,
        )
        ok = proc.returncode == expected
        failures += not ok
        print(f"{'ok ' if ok else 'BAD'} {hook} expected={expected} got={proc.returncode}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
