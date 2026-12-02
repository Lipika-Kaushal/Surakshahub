#!/usr/bin/env python3
"""PreToolUse guard for Write/Edit: blocks secret files, secret-looking content and test weakening.

Exit code 2 = block the tool call; stderr is shown to the agent.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import PurePath

SECRET_PATTERNS = [
    re.compile(r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"AKIA[0-9A-Z]{16}"),  # AWS access key id
    re.compile(r"ghp_[A-Za-z0-9]{36}"),  # GitHub token
    re.compile(r"sk_live_[A-Za-z0-9]{16,}"),  # Stripe live key
    re.compile(r"(?i)(jwt_secret|password|api_key|secret_key)\s*[:=]\s*['\"][^'\"\s]{12,}['\"]"),
]
WEAKENING_PATTERNS = [
    re.compile(r"@pytest\.mark\.(skip|xfail)"),
    re.compile(r"\bit\.skip\(|\bdescribe\.skip\(|\btest\.skip\("),
    re.compile(r"#\s*type:\s*ignore(?!\[)"),
    re.compile(r"--cov-fail-under=([0-7]?\d)\b"),
]
ALLOWED_SECRET_FILES = {".env.example"}


def block(msg: str) -> None:
    print(f"BLOCKED by .claude/hooks/guard_files.py: {msg}", file=sys.stderr)
    sys.exit(2)


def main() -> None:
    payload = json.load(sys.stdin)
    tool_input = payload.get("tool_input", {})
    path = str(tool_input.get("file_path", ""))
    name = PurePath(path).name
    text = "\n".join(str(tool_input.get(k, "")) for k in ("content", "new_string")) + "\n".join(
        str(e.get("new_string", "")) for e in tool_input.get("edits", []) or []
    )

    if name.startswith(".env") and name not in ALLOWED_SECRET_FILES:
        block(f"writing {name} is not allowed; put placeholders in .env.example instead.")
    if name.endswith((".pem", ".key")):
        block("private key files must never be written to the repo.")
    if "/tests/" not in path and "test_" not in name:
        for pat in SECRET_PATTERNS:
            if pat.search(text):
                block("content looks like a hardcoded secret. Read it from Settings/env instead.")
    for pat in WEAKENING_PATTERNS:
        if pat.search(text):
            block(
                f"pattern '{pat.pattern}' weakens the harness "
                "(skip/xfail/blanket ignore/low coverage). "
                "Fix the underlying problem or ask a human for approval."
            )


if __name__ == "__main__":
    main()
