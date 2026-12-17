"""Build tasks/public_all.jsonl from the tracked raw JevBench tiers.

easy.jsonl / original.jsonl / hard.jsonl are the raw JevBench records. The
runner needs each one converted (nested `question` flattened, a score task's
expected level as a string) and the three merged in tier order. The merged
file is gitignored, so it is rebuilt here instead of being copied by hand:
concatenating the raw files would leave `question_type` and the other fields
the runner reads missing.

Run from any working directory:

    python scripts/prepare_public_tasks.py          # write, then validate
    python scripts/prepare_public_tasks.py --check  # validate only

Exit status is non-zero when the result is not 231 tasks with unique IDs.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
PROJ = SCRIPTS.parent
sys.path.insert(0, str(PROJ))
sys.path.insert(0, str(SCRIPTS))

from convert_jevbench import convert  # noqa: E402
from llm_eval.task import dataset_hash, load_tasks  # noqa: E402

TIERS = ("easy", "original", "hard")
TIER_SIZES = {"easy": 48, "original": 72, "hard": 111}
MERGED = "public_all.jsonl"


def convert_tier(raw_path: Path) -> list[dict]:
    records = []
    for line in raw_path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            records.append(convert(json.loads(line)))
    return records


def _dump(records: list[dict]) -> str:
    return "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tasks-dir", default=str(PROJ / "tasks"),
                        help="directory holding easy/original/hard.jsonl (default: tasks/)")
    parser.add_argument("--check", action="store_true",
                        help="verify an existing public_all.jsonl instead of writing it")
    args = parser.parse_args(argv)
    tasks_dir = Path(args.tasks_dir)

    converted: dict[str, list[dict]] = {}
    for tier in TIERS:
        raw_path = tasks_dir / f"{tier}.jsonl"
        if not raw_path.exists():
            print(f"missing {raw_path}; run scripts/fetch_public_tasks.sh first", file=sys.stderr)
            return 1
        converted[tier] = convert_tier(raw_path)
        if len(converted[tier]) != TIER_SIZES[tier]:
            print(f"{tier}.jsonl: expected {TIER_SIZES[tier]} records, found {len(converted[tier])}",
                  file=sys.stderr)
            return 1

    merged = tasks_dir / MERGED
    if args.check:
        if not merged.exists():
            print(f"{merged} does not exist; run without --check to build it", file=sys.stderr)
            return 1
        current = [line for line in merged.read_text(encoding="utf-8").splitlines() if line.strip()]
        if current != [json.dumps(r, ensure_ascii=False) for tier in TIERS for r in converted[tier]]:
            print(f"{merged} differs from what the raw tiers produce; rebuild it", file=sys.stderr)
            return 1
    else:
        for tier in TIERS:
            (tasks_dir / f"{tier}.llmeval.jsonl").write_text(_dump(converted[tier]), encoding="utf-8")
        merged.write_text(_dump([r for tier in TIERS for r in converted[tier]]), encoding="utf-8")

    tasks = load_tasks(str(merged))
    ids = [t.id for t in tasks]
    total = sum(TIER_SIZES.values())
    if len(tasks) != total or len(set(ids)) != len(ids):
        print(f"expected {total} tasks with unique IDs, got {len(tasks)} tasks / {len(set(ids))} unique",
              file=sys.stderr)
        return 1
    print(f"{merged}: {len(tasks)} tasks, {len(set(ids))} unique IDs, "
          f"dataset_hash {dataset_hash(tasks)[:16]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
