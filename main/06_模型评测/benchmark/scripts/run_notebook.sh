#!/usr/bin/env bash
# run_notebook.sh — execute a copy of notebooks/laya_vs_jev.ipynb headlessly.
#
# Pre-conditions:
#   - none for the default run: the notebook locates the project, prepares the
#     task bank and reads benchmark/.env itself
#   - JEV_EVAL_RUN_LIVE=1 to send real requests to Jev (needs TYPESAFE_API_KEY)
#   - Laya serve up (./scripts/start_laya_serve.sh) only for the Laya comparison
#
# Usage:
#   ./scripts/run_notebook.sh                    # offline: mock run + archived runs
#   JEV_EVAL_RUN_LIVE=1 ./scripts/run_notebook.sh
#
# Outputs:
#   - notebooks/laya_vs_jev_executed.ipynb   (executed copy with outputs; not tracked)
#   - with JEV_EVAL_RUN_LIVE=1: runs/notebook-demo/<RUN_ID>/<runner>/ results

set -euo pipefail

PROJ="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROJ"

NOTEBOOK="$PROJ/notebooks/laya_vs_jev.ipynb"
OUTPUT="$PROJ/notebooks/laya_vs_jev_executed.ipynb"
TIMEOUT=1800

# The repository environment is main/.venv (see main/setup_env.sh).
MAIN="$(cd "$PROJ/../.." && pwd)"
if [ -x "$MAIN/.venv/bin/python" ]; then
    PY="$MAIN/.venv/bin/python"
elif [ -x "$MAIN/.venv/Scripts/python.exe" ]; then
    PY="$MAIN/.venv/Scripts/python.exe"
else
    echo "=== no main/.venv — falling back to python3 ===" >&2
    PY="$(command -v python3)"
fi

if [ ! -f "$NOTEBOOK" ]; then
    echo "ERROR: $NOTEBOOK not found — generate it with notebooks/_build.py first." >&2
    exit 1
fi

if [ "${JEV_EVAL_RUN_LIVE:-0}" = "1" ]; then
    echo "=== live run requested: the notebook will send real requests to Jev ==="
    # Quick liveness check for the optional self-hosted comparison
    if ! curl -sf http://127.0.0.1:8811/healthz > /dev/null 2>&1; then
        echo "WARNING: Laya serve at 127.0.0.1:8811 not responding — only Jev will run."
        echo "         Run ./scripts/start_laya_serve.sh first to include it."
    fi
fi

echo "=== executing notebook ==="
echo "    notebook: $NOTEBOOK"
echo "    output:   $OUTPUT"
echo "    timeout:  ${TIMEOUT}s"
echo "    python:   $PY"

cp "$NOTEBOOK" "$OUTPUT"
"$PY" -m jupyter execute "$OUTPUT" --startup_timeout=60 --timeout="$TIMEOUT"

echo
echo "=== done ==="
echo "产物："
echo "  - $OUTPUT"
if [ "${JEV_EVAL_RUN_LIVE:-0}" = "1" ]; then
    echo "  - runs/notebook-demo/jev-native-<日期>/jev/  （results.jsonl、ledger.jsonl；raw/ 与日志不入库）"
fi
