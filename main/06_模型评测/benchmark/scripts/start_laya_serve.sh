#!/usr/bin/env bash
# start_laya_serve.sh — launch the local Laya server (`python -m laya.serve`) in the background.
#
# The server code and its virtualenv live with the model materials:
#   main/11_知识库/jev-cookbook/laya-model/     (override with LAYA_HOME)
# The checkpoint is downloaded separately; see that directory's README.md.
#
# Writes PID to runs/laya_serve.pid and logs to runs/laya_serve.log.
# Waits up to 180 s for /healthz to respond before exiting (the checkpoint is
# loaded once at startup).
#
# Env knobs (also read from .env if present):
#   LAYA_MODEL_DIR  required: directory of the downloaded checkpoint,
#                   e.g. .../laya/models/multilingual
#   LAYA_DEVICE     optional: cuda | mps | cpu; unset lets the server pick
#                   CUDA, then MPS, then CPU
#   LAYA_HOST       default: 127.0.0.1
#   LAYA_PORT       default: 8811

set -euo pipefail

PROJ="$(cd "$(dirname "$0")/.." && pwd)"
LAYA_HOME="${LAYA_HOME:-"$PROJ/../../11_知识库/jev-cookbook/laya-model"}"
mkdir -p "$PROJ/runs"

PID="$PROJ/runs/laya_serve.pid"
LOG="$PROJ/runs/laya_serve.log"

# Load .env if present (without echoing secrets)
if [ -f "$PROJ/.env" ]; then
    set -a
    while IFS='=' read -r key val; do
        case "$key" in ''|\#*) continue ;; esac
        val="${val#"${val%%[![:space:]]*}"}"
        val="${val%"${val##*[![:space:]]}"}"
        case "$key" in
            LAYA_MODEL_DIR|LAYA_DEVICE|LAYA_HOST|LAYA_PORT) export "$key=$val" ;;
        esac
    done < "$PROJ/.env"
    set +a
fi

if [ ! -f "$LAYA_HOME/code/laya/serve.py" ]; then
    echo "[laya_serve] Laya server code not found at $LAYA_HOME/code/laya/serve.py" >&2
    echo "            set LAYA_HOME to the directory that holds code/ and .venv/" >&2
    exit 1
fi
if [ -z "${LAYA_MODEL_DIR:-}" ]; then
    echo "[laya_serve] LAYA_MODEL_DIR is not set: download the checkpoint first" >&2
    echo "            instructions: $LAYA_HOME/README.md" >&2
    exit 1
fi
export LAYA_HOST="${LAYA_HOST:-127.0.0.1}"
export LAYA_PORT="${LAYA_PORT:-8811}"
export USE_TF=0

if [ -x "$LAYA_HOME/.venv/bin/python" ]; then
    PY="$LAYA_HOME/.venv/bin/python"
elif [ -x "$LAYA_HOME/.venv/Scripts/python.exe" ]; then
    PY="$LAYA_HOME/.venv/Scripts/python.exe"
else
    echo "[laya_serve] venv not found under $LAYA_HOME/.venv — falling back to python3" >&2
    PY="$(command -v python3)"
fi

echo "[laya_serve] launching:"
echo "    LAYA_MODEL_DIR=$LAYA_MODEL_DIR"
echo "    LAYA_DEVICE=${LAYA_DEVICE:-auto (cuda, mps, cpu)}"
echo "    LAYA_HOST=$LAYA_HOST  LAYA_PORT=$LAYA_PORT"
echo "    python=$PY"

# Kill any previous instance bound to this PID file
if [ -f "$PID" ] && kill -0 "$(cat "$PID")" 2>/dev/null; then
    echo "[laya_serve] killing stale pid=$(cat "$PID")"
    kill "$(cat "$PID")" 2>/dev/null || true
    sleep 1
fi

# `python -m laya.serve` needs the directory that holds the laya/ package on
# PYTHONPATH, as described in laya-model/README.md.
(
    cd "$LAYA_HOME"
    PYTHONPATH="code:${PYTHONPATH:-}" nohup "$PY" -m laya.serve \
        --host "$LAYA_HOST" --port "$LAYA_PORT" \
        > "$LOG" 2>&1 &
    echo $! > "$PID"
)

echo "[laya_serve] started pid=$(cat "$PID") log=$LOG"

# Wait up to 180 s for /healthz
READY_URL="http://$LAYA_HOST:$LAYA_PORT/healthz"
for i in $(seq 1 180); do
    if curl -sf "$READY_URL" > /dev/null 2>&1; then
        echo "[laya_serve] ready in ${i}s"
        curl -s "$READY_URL"; echo
        exit 0
    fi
    # Detect early crash
    if ! kill -0 "$(cat "$PID")" 2>/dev/null; then
        echo "[laya_serve] crashed during startup. last log lines:" >&2
        tail -n 30 "$LOG" >&2 || true
        exit 1
    fi
    sleep 1
done

echo "[laya_serve] timeout waiting for $READY_URL" >&2
tail -n 30 "$LOG" >&2 || true
exit 1
