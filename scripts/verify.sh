#!/usr/bin/env bash
# Local harness = what CI runs before Snyk/Docker. Exits non-zero if ANY mandatory check fails.
# Usage: bash scripts/verify.sh            (all)
#        bash scripts/verify.sh backend    (backend only)
#        bash scripts/verify.sh frontend   (frontend only)
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SCOPE="${1:-all}"
declare -a RESULTS=()
FAILED=0

run() {  # run <label> <dir> <command...>
  local label="$1" dir="$2"; shift 2
  local log; log="$(mktemp)"
  if (cd "$dir" && "$@") >"$log" 2>&1; then
    RESULTS+=("PASS  $label")
  else
    RESULTS+=("FAIL  $label")
    FAILED=1
    echo "---- $label (last 30 lines) ----"; tail -n 30 "$log"
  fi
  rm -f "$log"
}

if [[ "$SCOPE" == "all" || "$SCOPE" == "backend" ]]; then
  run "architecture guardrails" "$ROOT" python3 scripts/check_architecture.py
  run "api contracts up to date" "$ROOT" python3 scripts/export_contracts.py --check
  run "agent hooks self-test" "$ROOT" python3 scripts/test_hooks.py
  run "tooling: ruff (scripts, e2e, hooks)" "$ROOT" ruff check scripts tests .claude/hooks
  LIB="$ROOT/backend/libs/suraksha-common"
  run "suraksha-common: ruff"   "$LIB" ruff check .
  run "suraksha-common: format" "$LIB" ruff format --check .
  run "suraksha-common: mypy"   "$LIB" mypy suraksha_common
  run "suraksha-common: pytest" "$LIB" pytest -q --cov=suraksha_common
  for svc_dir in "$ROOT"/backend/services/*/; do
    svc="$(basename "$svc_dir")"
    run "$svc: ruff"   "$svc_dir" ruff check .
    run "$svc: format" "$svc_dir" ruff format --check .
    run "$svc: mypy"   "$svc_dir" mypy app
    run "$svc: pytest (unit+api+contract, cov>=80)" "$svc_dir" pytest -q
  done
fi

if [[ "$SCOPE" == "all" || "$SCOPE" == "frontend" ]]; then
  FE="$ROOT/frontend"
  run "frontend: eslint"    "$FE" npm run --silent lint
  run "frontend: typecheck" "$FE" npm run --silent typecheck
  run "frontend: vitest"    "$FE" npm run --silent test
  run "frontend: build"     "$FE" npm run --silent build
fi

echo
echo "================ SurakshaHub harness summary ================"
printf '%s\n' "${RESULTS[@]}"
echo "============================================================="
if [[ $FAILED -ne 0 ]]; then echo "RESULT: FAILED"; exit 1; fi
echo "RESULT: ALL CHECKS PASSED"
