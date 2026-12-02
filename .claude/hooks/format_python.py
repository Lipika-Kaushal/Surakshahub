#!/usr/bin/env python3
"""PostToolUse: run `ruff format` + `ruff check --fix` on an edited Python file (best effort)."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys


def main() -> None:
    path = str(json.load(sys.stdin).get("tool_input", {}).get("file_path", ""))
    if not path.endswith(".py") or shutil.which("ruff") is None:
        return
    subprocess.run(["ruff", "format", path], capture_output=True, check=False)
    subprocess.run(["ruff", "check", "--fix", path], capture_output=True, check=False)


if __name__ == "__main__":
    main()
