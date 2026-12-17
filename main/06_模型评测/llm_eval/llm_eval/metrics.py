"""Aggregate metrics from per-task scored results.

Conventions match the JevBench README:
  * Accuracy: argmax for classification; ordinal reports both argmax accuracy
    and probability-weighted MAE.
  * Brier: multi-class sum over the exact label set; binary uses 2-class
    convention so numbers are comparable.
  * ECE: top-label confidence, 10 equal-width bins.
  * Latency: p50 / p95 across answered requests (errors excluded).
  * Paraphrase: both-correct consistency over paraphrase pairs.
  * Empty metrics return None with n=0, not 0.0.

Two rules the summary depends on:
  * `accuracy` is conditional on answers that could be scored; `valid_coverage`
    and `all_task_accuracy` say how much of the frozen task set that was.
  * The reference baselines are computed from the task set alone, so they do
    not depend on which answers a run happened to produce.
"""
from __future__ import annotations

import math
from collections import defaultdict


def percentile(values: list, q: float) -> float | None:
    if not values:
        return None
    vals = sorted(values)
    k = (len(vals) - 1) * q
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return vals[int(k)]
    return vals[f] * (c - k) + vals[c] * (k - f)


def latency_summary(seconds: list) -> dict:
    ok = [v for v in seconds if v is not None]
    return {
        "n": len(ok),
        "p50_s": percentile(ok, 0.5),
        "p95_s": percentile(ok, 0.95),
    }


def brier_score(probs: dict, expected_label: str, labels: list) -> float:
    if len(labels) == 2 and expected_label in labels:
        p_yes = probs[expected_label]
        no_label = labels[0] if labels[1] == expected_label else labels[1]
        p_no = probs[no_label]
        return (p_yes - 1.0) ** 2 + (p_no - 0.0) ** 2
    return sum(
        (float(probs.get(lab, 0.0)) - (1.0 if lab == expected_label else 0.0)) ** 2
        for lab in labels
    )


def ece_top_label(pairs: list, n_bins: int = 10) -> dict:
    """Expected calibration error over (confidence, correct) pairs."""
    bins = [
        {"lo": i / n_bins, "hi": (i + 1) / n_bins, "n": 0, "conf_sum": 0.0, "correct": 0}
        for i in range(n_bins)
    ]
    for conf, correct in pairs:
        conf = min(max(float(conf), 0.0), 1.0)
        idx = min(int(conf * n_bins), n_bins - 1)
        b = bins[idx]
        b["n"] += 1
        b["conf_sum"] += conf
        b["correct"] += 1 if correct else 0
    n_total = sum(b["n"] for b in bins)
    ece = 0.0
    for b in bins:
        if b["n"]:
            acc = b["correct"] / b["n"]
            mean_conf = b["conf_sum"] / b["n"]
            ece += (b["n"] / n_total) * abs(acc - mean_conf)
    return {
        "ece": ece if n_total else None,
        "n": n_total,
        "bins": [
            {
                "lo": b["lo"],
                "hi": b["hi"],
                "n": b["n"],
                "mean_confidence": (b["conf_sum"] / b["n"]) if b["n"] else None,
                "accuracy": (b["correct"] / b["n"]) if b["n"] else None,
            }
            for b in bins
        ],
    }


def ordinal_mae(pairs: list) -> float | None:
    """Mean absolute error over (expected_level:int, predicted_ev:float)."""
    if not pairs:
        return None
    return sum(abs(e - p) for e, p in pairs) / len(pairs)


def paraphrase_consistency(results_by_id: dict, tasks_by_id: dict) -> dict:
    """Both-correct consistency over paraphrase pairs."""
    groups: dict[str, list[str]] = defaultdict(list)
    for tid, t in tasks_by_id.items():
        if t.group:
            groups[t.group].append(tid)
    n_pairs = n_answered = n_correct = n_unscorable = 0
    for _, ids in sorted(groups.items()):
        if len(ids) < 2:
            continue
        n_pairs += 1
        outcomes = [results_by_id.get(i) for i in ids]
        if any(o is None or not o.get("valid") for o in outcomes):
            continue
        n_answered += 1
        if any(o.get("correct_value") is None for o in outcomes):
            n_unscorable += 1
            continue
        if all(o.get("correct_value") for o in outcomes):
            n_correct += 1
    return {
        "pairs": n_pairs,
        "both_answered_valid": n_answered,
        "both_correct": n_correct,
        "unscorable_expected_none": n_unscorable,
        "consistency": (n_correct / n_answered) if n_answered else None,
    }


def _mode(labels: list) -> str:
    """Most frequent label; ties go to the one that appears first in `labels`."""
    counts: dict = {}
    first: dict = {}
    for index, lab in enumerate(labels):
        counts[lab] = counts.get(lab, 0) + 1
        first.setdefault(lab, index)
    return max(counts, key=lambda lab: (counts[lab], -first[lab]))


def _group_key(task) -> tuple:
    """Tasks share a group only when family and exact label set both match."""
    return (task.family, tuple(sorted(map(str, task.labels))))


def constant_baseline(tasks_by_id: dict, fit_splits=None, eval_splits=None) -> dict:
    """Score the best constant prediction per (family, exact label set) group.

    The constant is chosen on the `fit_splits` tasks and scored on the
    `eval_splits` tasks; `None` means every task, so the default number is
    in-sample. Ties go to the lexicographically smallest label. A group never
    seen while fitting gets no prediction: it lowers coverage and never counts
    as correct.
    """
    def pick(splits):
        return [t for t in tasks_by_id.values()
                if t.expected is not None and (splits is None or t.split in splits)]

    fitted: dict = {}
    for task in pick(fit_splits):
        fitted.setdefault(_group_key(task), []).append(task.expected)
    constant = {}
    for key, labels in fitted.items():
        counts = defaultdict(int)
        for lab in labels:
            counts[lab] += 1
        top = max(counts.values())
        constant[key] = min(lab for lab, c in counts.items() if c == top)
    evaluation = pick(eval_splits)
    covered = sum(1 for t in evaluation if _group_key(t) in constant)
    correct = sum(1 for t in evaluation if constant.get(_group_key(t)) == t.expected)
    n = len(evaluation)
    return {
        "n": n,
        "n_covered": covered,
        "correct": correct,
        "coverage": (covered / n) if n else None,
        "accuracy_covered": (correct / covered) if covered else None,
        "accuracy_all": (correct / n) if n else None,
        "n_groups": len(constant),
        "fit": "in_sample" if fit_splits is None else sorted(fit_splits),
    }


def reference_baselines(tasks_by_id: dict) -> dict:
    """Model-free reference numbers computed from the frozen task set alone.

    None of these read the rows a run produced, so a missing, invalid or
    unattempted answer moves the model's accuracy but never its reference.
    """
    tasks = [t for t in tasks_by_id.values() if t.expected is not None]
    n = len(tasks)
    empty = {
        "n_tasks_with_expected": n,
        "majority_class_accuracy": None,
        "majority_mode_not_selectable": None,
        "constant_in_sample": constant_baseline(tasks_by_id),
        "uniform_random_accuracy": None,
    }
    if not n:
        return empty
    family_expected: dict = defaultdict(list)
    for task in tasks:
        family_expected[task.family].append(task.expected)
    modes = {fam: _mode(labels) for fam, labels in family_expected.items()}
    return {
        "n_tasks_with_expected": n,
        # In-sample frequency of each family's most common label. It is a
        # description of the label distribution, not a floor for accuracy:
        # a family may mix several label sets, so its mode is not always
        # one of the labels a task in it can even receive.
        "majority_class_accuracy": sum(t.expected == modes[t.family] for t in tasks) / n,
        "majority_mode_not_selectable": sum(modes[t.family] not in t.labels for t in tasks),
        "constant_in_sample": constant_baseline(tasks_by_id),
        "uniform_random_accuracy": sum(1 / len(t.labels) for t in tasks) / n,
    }


def _cost_or_none(value):
    if value is None:
        return None
    try:
        amount = float(value)
    except (TypeError, ValueError):
        return None
    return amount if math.isfinite(amount) else None


def aggregate(results: list[dict], tasks_by_id: dict) -> dict:
    """Reduce per-task scored records to summary stats.

    `results` is a list of dicts produced by scorer.score_distribution.
    `tasks_by_id` is the frozen task set: coverage, all-task accuracy and the
    reference baselines use it as their denominator, so a run that stops early
    shrinks the model's numbers and leaves the references untouched.
    """
    n_results = len(results)
    n_planned = len(tasks_by_id) or n_results
    scorable_planned = sum(1 for t in tasks_by_id.values() if t.expected is not None)
    summary: dict = {
        "n_tasks": n_planned,
        "n_results": n_results,
        "n_unattempted": 0,
        "n_scorable": 0,
        "n_scorable_planned": scorable_planned or None,
        "n_valid": 0,
        "n_correct": 0,
        "valid_coverage": None,
        "schema_validity": None,
        "schema_validity_strict": None,
        "accuracy": None,
        "all_task_accuracy": None,
        "n_unscorable_expected_none": 0,
        "majority_class_accuracy": None,
        "reference_baselines": reference_baselines(tasks_by_id),
        "brier": None,
        "ece": None,
        "ece_bins": [],
        "ordinal_mae": None,
        "p50_s": None,
        "p95_s": None,
        "cost_usd_total": None,
        "cost_unknown_rows": 0,
        "cost_usd_complete": False,
        "paraphrase_consistency": None,
        "per_family": {},
    }
    baselines = summary["reference_baselines"]
    summary["majority_class_accuracy"] = baselines["majority_class_accuracy"]
    if not results:
        return summary

    n_strict = sum(1 for r in results if r.get("strict_valid"))
    n_valid = sum(1 for r in results if r.get("valid"))
    unattempted = sum(1 for r in results if r.get("status") == "unattempted")
    scorable = [r for r in results if r.get("correct_value") is not None]
    n_scorable = len(scorable)
    n_correct = sum(1 for r in scorable if r.get("correct_value"))
    denominator = scorable_planned or n_scorable
    # A valid answer to a task without an expected label is well-formed but
    # unscorable; it is counted on its own instead of as a miss.
    def _unscorable(r):
        task = tasks_by_id.get(r["task_id"])
        return bool(r.get("valid")) and task is not None and task.expected is None

    summary.update({
        "n_unattempted": unattempted,
        "n_scorable": n_scorable,
        "n_valid": n_valid,
        "n_correct": n_correct,
        "valid_coverage": n_valid / n_planned,
        "schema_validity": (n_valid / n_results) if n_results else None,
        "schema_validity_strict": (n_strict / n_results) if n_results else None,
        # Conditional accuracy: only answers that could be scored. Whether that
        # is most of the task set or a lucky prefix is what valid_coverage and
        # all_task_accuracy are for.
        "accuracy": (n_correct / n_scorable) if n_scorable else None,
        "all_task_accuracy": (n_correct / denominator) if denominator else None,
        "n_unscorable_expected_none": sum(1 for r in results if _unscorable(r)),
    })

    per_family_correct: dict = defaultdict(list)
    for r in scorable:
        task = tasks_by_id.get(r["task_id"])
        if task is not None:
            per_family_correct[task.family].append(r.get("correct_value"))
    family_planned: dict = defaultdict(int)
    for task in tasks_by_id.values():
        if task.expected is not None:
            family_planned[task.family] += 1
    per_family = {
        fam: {
            "n": len(vs),
            "n_tasks": family_planned.get(fam, len(vs)),
            "correct": sum(vs),
            "accuracy": (sum(vs) / len(vs)) if vs else None,
            "all_task_accuracy": (
                sum(vs) / family_planned[fam] if family_planned.get(fam) else None
            ),
        }
        for fam, vs in per_family_correct.items()
    }

    # Brier / ECE / MAE
    briers = [
        r["brier"]
        for r in results
        if r.get("brier") is not None
    ]
    ece_pairs = [r["ece_pair"] for r in results if r.get("ece_pair")]
    mae_pairs = [r["mae_pair"] for r in results if r.get("mae_pair")]

    ece = ece_top_label(ece_pairs) if ece_pairs else {"ece": None, "n": 0, "bins": []}

    # Latency — populated by runner. Only requests the adapter answered count:
    # a refused connection or an unattempted task has no model latency, and a
    # refused connection is fast in exactly the wrong way.
    latencies = [r.get("latency_s") for r in results
                 if r.get("latency_s") is not None and r.get("status") not in ("error", "unattempted")]
    lat = latency_summary(latencies)

    # Cost — populated by runner. A row without a price is unknown, not free:
    # only a row that was never attempted is a known zero. The total adds up
    # what is known and says how many rows it does not cover.
    costs = [
        0.0 if r.get("status") == "unattempted" else _cost_or_none(r.get("cost_usd"))
        for r in results
    ]
    known = [c for c in costs if c is not None]
    summary.update({
        "cost_usd_total": sum(known) if known else None,
        "cost_unknown_rows": len(costs) - len(known),
        "cost_usd_complete": len(known) == len(costs),
    })

    # Paraphrase consistency.
    res_by_id = {r["task_id"]: r for r in results}
    para = paraphrase_consistency(res_by_id, tasks_by_id)

    summary.update({
        "brier": (sum(briers) / len(briers)) if briers else None,
        "ece": ece["ece"],
        "ece_bins": ece["bins"],
        "ordinal_mae": ordinal_mae(mae_pairs),
        "p50_s": lat["p50_s"],
        "p95_s": lat["p95_s"],
        "paraphrase_consistency": para,
        "per_family": per_family,
    })
    return summary


# ──────────────────────────────────────────────────────────────────────
# Teaching composite — a local simplification that borrows the axis
# formulas of upstream JevBench v1.3.0 (four-axis geometric mean with a
# low-Intelligence penalty). It is NOT the official score: upstream also
# corrects its chance baseline per stratum, fits calibration against a
# target distribution and combines p50 with p95 for speed, and v1.4.0
# moved to a harmonic mean with speed and cost penalties. Without the
# sealed items the public 231 tasks cannot reproduce the leaderboard.
# ──────────────────────────────────────────────────────────────────────
#
#   Score = geometric_mean( Intelligence, Calibration, Speed, Cost )
#     when Intelligence < 50, multiply the score by (Intelligence / 50)².
#
# Axis definitions:
#   Intelligence  — chance-corrected accuracy:
#                     (accuracy - chance) / (1 - chance), clipped at 0, * 100
#                   where chance = 1 / max_label_size observed in the dataset.
#   Calibration   — derived from ECE:  100 - 100 * ECE
#                   (ECE is in [0,1]; this maps ECE=0 → 100, ECE≥1 → 0).
#   Speed         — log10 scale on p50: 100 - 20 * log10(s / 0.1s)
#                   → 0.1s = 100, 1s = 80, 10s = 60, 100s = 40 (clamped at 0).
#   Cost          — log10 scale on $/1k decisions:
#                   100 - 30 * log10($ / $0.001), clamped at 0 and 100
#                   → $0 = 100, $0.001 = 100, $0.01 = 70, $0.10 = 40, $1 = 10.
#
# A null on any axis yields a null composite (no synthesis). An unpriced
# route has a null Cost axis; a self-hosted route priced at $0 has Cost = 100.

def _clip(v, lo, hi):
    if v is None:
        return None
    return max(lo, min(hi, v))


def intelligence_score(accuracy: float | None, chance: float | None) -> float | None:
    if accuracy is None or chance is None or chance >= 1:
        return None
    return _clip((accuracy - chance) / (1.0 - chance) * 100.0, 0.0, 100.0)


def calibration_score(ece: float | None) -> float | None:
    if ece is None:
        return None
    return _clip(100.0 - 100.0 * max(0.0, float(ece)), 0.0, 100.0)


def speed_score(p50_s: float | None) -> float | None:
    if p50_s is None or p50_s <= 0:
        return None
    return _clip(100.0 - 20.0 * math.log10(float(p50_s) / 0.1), 0.0, 100.0)


def cost_score(cost_per_1k_decisions_usd: float | None) -> float | None:
    if cost_per_1k_decisions_usd is None:
        return None
    if cost_per_1k_decisions_usd <= 0:
        return 100.0
    return _clip(100.0 - 30.0 * math.log10(float(cost_per_1k_decisions_usd) / 0.001), 0.0, 100.0)


def geometric_mean(values: list) -> float | None:
    """Geometric mean of axis scores; any missing axis makes the result missing."""
    if not values or any(v is None for v in values):
        return None
    if any(v <= 0 for v in values):
        return 0.0
    return (math.prod(values)) ** (1.0 / len(values))


def jevbench_score(
    *,
    accuracy: float | None,
    n_scorable: int,
    label_set_size_max: int,
    ece: float | None,
    p50_s: float | None,
    cost_usd_total: float | None,
    n_tasks: int,
) -> dict:
    """Compute the four axis scores and the teaching composite in 0-100.

    Inputs come straight from the public summary. Returns a dict with
    axes + composite + the chance / cost-per-1k / low-Intelligence flag.
    A null axis propagates as null in the composite (no synthesis); the
    axes that do exist are still reported for diagnosis.
    """
    chance = (1.0 / label_set_size_max) if label_set_size_max > 1 else None
    intel = intelligence_score(accuracy, chance)
    cal = calibration_score(ece)
    spd = speed_score(p50_s)
    cost_per_1k = (
        (cost_usd_total / n_tasks * 1000.0)
        if (cost_usd_total is not None and n_tasks)
        else None
    )
    cst = cost_score(cost_per_1k)

    axes = {
        "intelligence": intel,
        "calibration": cal,
        "speed": spd,
        "cost": cst,
    }
    missing = [name for name, value in axes.items() if value is None]
    composite = geometric_mean(list(axes.values()))
    penalty_applied = False
    if composite is not None and intel is not None and intel < 50.0:
        composite = composite * (intel / 50.0) ** 2
        penalty_applied = True

    return {
        "axes": axes,
        "axes_missing": missing,
        "chance_baseline": chance,
        "cost_usd_per_1k": cost_per_1k,
        "intelligence_penalty_applied": penalty_applied,
        "n_scorable": n_scorable,
        "label_set_size_max": label_set_size_max,
        "score": composite,
        "basis": "teaching_simplification_reference_v1.3.0",
    }