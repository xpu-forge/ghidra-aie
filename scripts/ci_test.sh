#!/bin/bash
# CI test runner for the AIE Ghidra extension.
#
# Validates Sleigh files exist, runs the SLEIGH compile, and runs pytest.
#
# Usage:
#     ./scripts/ci_test.sh
#
# Exit codes:
#     0 - All checks passed
#     1 - One or more checks failed

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
LANG_DIR="$PROJECT_DIR/data/languages"

PASS=0
FAIL=0
ERRORS=""

check() {
    local desc="$1"
    shift
    echo -n "  $desc ... "
    if "$@" >/dev/null 2>&1; then
        echo "OK"
        PASS=$((PASS + 1))
    else
        echo "FAIL"
        FAIL=$((FAIL + 1))
        ERRORS="$ERRORS\n  - $desc"
    fi
}

file_exists() {
    [ -f "$1" ]
}

echo "========================================"
echo "AIE Ghidra Extension - CI Tests"
echo "========================================"
echo ""

echo "[1/3] Checking Sleigh language files..."
EXPECTED_SLASPECS=(
    aie_aie1
    aie_aieml
    aie_aie2
)
EXPECTED_SINCS=(
    aie_base
    aie_scalar
    aie_alu
    aie_flow
    aie_memory
    aie_vector
    aie_float
    aie_misc
)

for spec in "${EXPECTED_SLASPECS[@]}"; do
    check "$spec.slaspec exists" file_exists "$LANG_DIR/${spec}.slaspec"
done
for sinc in "${EXPECTED_SINCS[@]}"; do
    check "$sinc.sinc exists" file_exists "$LANG_DIR/${sinc}.sinc"
done
echo ""

echo "[2/3] Compiling SLEIGH specs..."
echo -n "  sleigh -a data/languages ... "
if [ -n "${GHIDRA_INSTALL_DIR:-}" ]; then
    cd "$PROJECT_DIR"
    if "$GHIDRA_INSTALL_DIR/support/sleigh" -a data/languages 2>&1 | \
            grep -q "3 languages successfully compiled"; then
        echo "OK"
        PASS=$((PASS + 1))
    else
        echo "FAIL"
        FAIL=$((FAIL + 1))
        ERRORS="$ERRORS\n  - sleigh did not report 3 languages compiled"
    fi
else
    echo "SKIP (GHIDRA_INSTALL_DIR not set)"
fi
echo ""

echo "[3/3] Running Python tests..."
echo -n "  pytest ... "
cd "$PROJECT_DIR"
if python3 -m pytest tests/ -q 2>&1; then
    echo "OK"
    PASS=$((PASS + 1))
else
    echo "FAIL"
    FAIL=$((FAIL + 1))
    ERRORS="$ERRORS\n  - pytest failed"
fi
echo ""

TOTAL=$((PASS + FAIL))
echo "========================================"
echo "Results: $PASS/$TOTAL passed, $FAIL failed"
echo "========================================"
if [ "$FAIL" -gt 0 ]; then
    echo -e "\nFailures:$ERRORS"
    exit 1
else
    echo "All checks passed."
    exit 0
fi
