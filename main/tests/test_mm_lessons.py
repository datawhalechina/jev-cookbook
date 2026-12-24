"""多模态实验室：维护历史分母、素材校验、验收规则的失败分支与跨目录加载。"""
import csv
import hashlib
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

import nbformat
import pytest

ROOT = Path(__file__).resolve().parents[2]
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
    (Evidence("query", None, True, 8, writes=0), "review"),
    (Evidence("command", False, True, 8, writes=1), "review"),
    (Evidence("command", None, True, 8), "review"),
])
def test_acceptance_distinguishes_missing_evidence_and_counterevidence(evidence, outcome):
    assert evaluate(evidence)[0] == outcome


def test_readonly_query_without_writes_cannot_pass_as_command():
    outcome, reason = evaluate(Evidence("query", None, True, 8, writes=0))
    assert outcome == "review"
    assert "只读查询" in reason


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
    manifest = (LAB / "data/assets.sha256").read_text(encoding="utf-8").splitlines()
    indexed = set()
    for line in manifest:
        digest, name = line.split(maxsplit=1)
        indexed.add(name)
        assert hashlib.sha256((LAB / name).read_bytes()).hexdigest() == digest
    assert indexed == {path.relative_to(LAB).as_posix() for path in (LAB / "assets").glob("*.png")}


@pytest.mark.parametrize("cwd", [ROOT, ROOT / "main", LAB])
def test_mm_notebooks_run_from_repo_root_main_and_lab_dir(cwd, monkeypatch):
    notebooks = sorted(LAB.glob("*.ipynb"))
    assert [p.name for p in notebooks] == [
        "M1_看图.ipynb",
        "M2_文字与单据.ipynb",
        "M2b_ComputerUse.ipynb",
        "M5_综合验收.ipynb",
    ]
    monkeypatch.chdir(cwd)
    for path in notebooks:
        nb = nbformat.read(path, as_version=4)
        scope = {"display": lambda *_a, **_kw: None}
        for cell in nb.cells:
            if cell.cell_type == "code":
                exec(compile(cell.source, f"{path.name}:{cell.id}", "exec"), scope)
