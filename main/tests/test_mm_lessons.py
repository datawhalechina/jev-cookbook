"""G：维护历史分母、素材校验和验收的失败分支。"""
import csv
import hashlib
import sys
from collections import defaultdict
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parents[1] / "MM_多模态决策实验室"
sys.path.insert(0, str(LAB))
from acceptance import Evidence, evaluate


@pytest.mark.parametrize("evidence, outcome", [
    (Evidence("command", True, True, 8, writes=1), "pass"),
    (Evidence("command", True, False, None), "fail"),
    (Evidence("command", True, True, 7), "fail"),
    (Evidence("command", True, True, None), "request"),
    (Evidence("command", True, None, 8), "request"),
    (Evidence("query", None, True, 8, writes=1), "review"),
    (Evidence("command", False, True, 8, writes=1), "review"),
    (Evidence("command", None, True, 8), "review"),
])
def test_acceptance_distinguishes_missing_evidence_and_counterevidence(evidence, outcome):
    assert evaluate(evidence)[0] == outcome


def test_failed_read_cannot_be_mislabeled_as_negative():
    outcome, reason = evaluate(Evidence("command", True, False, 8, read_ok=False))
    assert outcome == "review"
    assert "读取失败" in reason


def test_group_totals_exclude_preference_and_separate_computer_use_protocols():
    with (LAB / "data/group_results.csv").open(encoding="utf-8") as f:
        groups = {row["group"]: row for row in csv.DictReader(f)}
    assert len(groups) == 25
    assert groups["image_emotion"]["questions"] == "17"
    assert groups["taste"]["questions"] == "20"
    totals = defaultdict(lambda: [0, 0, 0, 0])
    for key, row in groups.items():
        scores = [row[p] for p in ("jev", "openai", "google")]
        if key == "taste":
            assert scores == ["", "", ""]
            continue
        group = row["category"]
        if group == "V6":
            group = "candidates" if key.startswith("click_") else "grid"
        values = [int(row["questions"]), *map(int, scores)]
        for index, value in enumerate(values):
            totals[group][index] += value
    assert dict(totals) == {
        "V1": [120, 113, 107, 115],
        "V2": [77, 70, 65, 69],
        "V3": [60, 60, 55, 60],
        "V4": [60, 60, 60, 60],
        "V5": [40, 34, 35, 33],
        "grid": [60, 46, 37, 48],
        "candidates": [60, 60, 57, 60],
    }
    assert [sum(values) for values in zip(*totals.values())] == [477, 443, 416, 445]


def test_original_media_hashes_are_complete():
    manifest = (LAB / "data/assets.sha256").read_text().splitlines()
    indexed = set()
    for line in manifest:
        digest, name = line.split(maxsplit=1)
        indexed.add(name)
        assert hashlib.sha256((LAB / name).read_bytes()).hexdigest() == digest
    assert indexed == {path.relative_to(LAB).as_posix() for path in (LAB / "assets").glob("*.png")}
