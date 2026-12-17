"""Summarize a results.jsonl into a public-safe aggregate.

public_export() deliberately ignores any summary passed in and recomputes
everything from the per-task records via an allowlist. A test proves a
private item's text cannot ride out with it.
"""
from __future__ import annotations

import json

from .metrics import aggregate, jevbench_score
from .task import Task

# Whitelist of fields allowed in the public summary. Anything else is dropped.
_PUBLIC_FIELDS = {
    "n_tasks",
    "n_results",
    "n_unattempted",
    "n_scorable",
    "n_scorable_planned",
    "n_valid",
    "n_correct",
    "valid_coverage",
    "schema_validity",
    "schema_validity_strict",
    "accuracy",
    "all_task_accuracy",
    "n_unscorable_expected_none",
    "majority_class_accuracy",
    "reference_baselines",
    "brier",
    "ece",
    "ece_bins",
    "ordinal_mae",
    "p50_s",
    "p95_s",
    "cost_usd_total",
    "cost_unknown_rows",
    "cost_usd_complete",
    "paraphrase_consistency",
    "per_family",
    "per_topic",
    "stop_reason",
    "run_meta",
    "jevbench_score",
}


def load_results(path: str) -> list[dict]:
    out = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def public_export(results: list[dict], tasks: list[Task], run_meta: dict | None = None) -> dict:
    tasks_by_id = {t.id: t for t in tasks}
    full = aggregate(results, tasks_by_id)
    full["run_meta"] = run_meta or {}
    # Per topic. `accuracy` stays conditional on scored answers; `n_tasks` and
    # `all_task_accuracy` keep the topic's whole planned size in view.
    per_topic: dict[str, dict] = {}
    for task in tasks:
        if task.topic:
            per_topic.setdefault(task.topic, {"n": 0, "correct": 0, "n_tasks": 0})
            if task.expected is not None:
                per_topic[task.topic]["n_tasks"] += 1
    for r in results:
        if r.get("correct_value") is None:
            continue
        task = tasks_by_id.get(r["task_id"])
        if task is None or not task.topic:
            continue
        bucket = per_topic[task.topic]
        bucket["n"] += 1
        bucket["correct"] += 1 if r["correct_value"] else 0
    per_topic = {
        topic: {
            "n": v["n"],
            "correct": v["correct"],
            "n_tasks": v["n_tasks"],
            "accuracy": (v["correct"] / v["n"]) if v["n"] else None,
            "all_task_accuracy": (v["correct"] / v["n_tasks"]) if v["n_tasks"] else None,
        }
        for topic, v in per_topic.items()
    }
    full["per_topic"] = per_topic

    # Teaching composite (see metrics.jevbench_score). Chance uses the largest
    # label-set size in the dataset; the cost denominator is the planned task
    # count, matching the chapter README, not the rows this run happened to write.
    # A total that leaves rows unpriced is not a Cost axis.
    max_label_set = 0
    for t in tasks:
        if t.labels:
            max_label_set = max(max_label_set, len(t.labels))
    full["jevbench_score"] = jevbench_score(
        accuracy=full.get("accuracy"),
        n_scorable=full.get("n_scorable") or 0,
        label_set_size_max=max_label_set,
        ece=full.get("ece"),
        p50_s=full.get("p50_s"),
        cost_usd_total=full.get("cost_usd_total") if full.get("cost_usd_complete") else None,
        n_tasks=len(tasks) or full.get("n_tasks") or 0,
    )

    return {k: v for k, v in full.items() if k in _PUBLIC_FIELDS}