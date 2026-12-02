#!/usr/bin/env python3
"""PreToolUse guard for Bash: blocks commands that bypass the harness or deploy."""

from __future__ import annotations

import json
import re
import sys

RULES: list[tuple[str, str]] = [
    (r"--no-verify", "skipping git hooks is not allowed"),
    (r"git\s+push\s+.*(--force|-f\b)", "force push is not allowed"),
    (r"snyk\s+ignore", "Snyk findings must not be suppressed by agents"),
    (
        r"gitleaks\s+.*--no-git.*--exit-code\s*0|gitleaks.*--exit-code\s*0",
        "gitleaks must fail on findings",
    ),
    (
        r"pytest\b.*(-p\s+no:|--deselect|\s-k\s+['\"]?not\b)",
        "deselecting tests to get green is not allowed",
    ),
    (r"(--cov-fail-under)=([0-7]?\d)\b", "coverage threshold may not be lowered"),
    (
        r"\b(deploy|kubectl\s+apply|helm\s+upgrade).*prod",
        "production deploys need explicit human approval",
    ),
    (r"\bcat\s+.*\.env\b(?!\.example)", "reading .env files is not allowed"),
]


def main() -> None:
    cmd = str(json.load(sys.stdin).get("tool_input", {}).get("command", ""))
    for pattern, reason in RULES:
        if re.search(pattern, cmd):
            print(f"BLOCKED by .claude/hooks/guard_bash.py: {reason}", file=sys.stderr)
            sys.exit(2)


if __name__ == "__main__":
    main()
