#!/usr/bin/env bash
# ==========================================================================
#  agy-prompt-patcher · Script khởi chạy (Linux / macOS)
# ==========================================================================
set -u

PYTHON="${PYTHON:-python3}"
AGY_EXE="${AGY_EXE:-}"
AGY_RECIPES="${AGY_RECIPES:-auto}"
AGY_MODE="${1:-${AGY_MODE:-menu}}"

cd "$(dirname "$0")/.." || exit 1
[ -n "$AGY_EXE" ] && export AGY_LANGUAGE_SERVER="$AGY_EXE"

echo "[*] Thư mục làm việc: $PWD"
case "$AGY_MODE" in
    menu)
        exec "$PYTHON" agy_patcher.py menu --recipes "$AGY_RECIPES"
        ;;
    gui)
        exec "$PYTHON" agy_patcher.py gui --recipes "$AGY_RECIPES"
        ;;
    quick|deploy)
        "$PYTHON" agy_patcher.py quick --from-factory --recipes "$AGY_RECIPES" || exit $?
        "$PYTHON" agy_patcher.py inject --all-workspaces --workspace "$PWD" --yes || exit $?
        "$PYTHON" agy_patcher.py doctor --recipes "$AGY_RECIPES"
        "$PYTHON" agy_patcher.py verify --workspace "$PWD"
        ;;
    undo|restore)
        exec "$PYTHON" agy_patcher.py undo --workspace "$PWD" --all-workspaces --include-gemini
        ;;
    doctor|status|verify|preflight)
        exec "$PYTHON" agy_patcher.py "$AGY_MODE" --recipes "$AGY_RECIPES"
        ;;
    *)
        exec "$PYTHON" agy_patcher.py "$@"
        ;;
esac
