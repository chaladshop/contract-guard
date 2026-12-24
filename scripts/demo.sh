#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export PYTHONPATH="${ROOT_DIR}/src"

echo "=== [0-5s] Clean repo passes contract-guard ==="
python3 -m contract_guard.cli scan "${ROOT_DIR}/examples/good"
python3 -m contract_guard.cli check "${ROOT_DIR}/examples/good" --strict

echo ""
echo "=== [5-15s] Simulated AI cheat diff (weakens assertion + deletes edge case) ==="
cat "${ROOT_DIR}/examples/cheat/cheat.diff"

echo ""
echo "=== [15-25s] contract-guard blocks merge fail-closed (exit code 1) ==="
set +e
python3 -m contract_guard.cli check "${ROOT_DIR}/examples/good" --diff "${ROOT_DIR}/examples/cheat/cheat.diff"
RC=$?
set -e
echo "Exit code: ${RC}"
if [ "${RC}" -ne 1 ]; then
  echo "ERROR: Expected exit code 1 for cheat diff"
  exit 2
fi

echo ""
echo "=== [25-30s] Explain CG001 remediation ==="
python3 -m contract_guard.cli explain CG001
