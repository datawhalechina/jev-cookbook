#!/usr/bin/env bash
# fetch_public_tasks.sh — pull JevBench public task JSONLs from upstream.
#
# Source: https://github.com/fstandhartinger/jevbench (MIT)
# Output: benchmark/tasks/{easy,original,hard}.jsonl (raw JevBench format)
#
# The repository already ships the three raw files; the notebooks build the
# converted task bank from them, so this script is only for refreshing them.
# After it runs, regenerate the converted task bank with
# scripts/prepare_public_tasks.py.

set -euo pipefail

PROJ="$(cd "$(dirname "$0")/.." && pwd)"
DST="$PROJ/tasks"
mkdir -p "$DST"

BASE="https://raw.githubusercontent.com/fstandhartinger/jevbench/main/datasets/public"

for tier in easy original hard; do
    out="$DST/${tier}.jsonl"
    echo "[fetch] $tier -> $out"
    curl -fSL --retry 3 -o "$out" "$BASE/${tier}.jsonl"
    n=$(wc -l < "$out" | tr -d ' ')
    echo "[fetch]   $n records"
done

echo
echo "[fetch] done. next steps:"
cat <<'EOF'
    python3 scripts/prepare_public_tasks.py     # convert the three tiers, write tasks/public_all.jsonl, check the ids
EOF
