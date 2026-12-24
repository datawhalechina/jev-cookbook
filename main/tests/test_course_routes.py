"""课程站点路由：构建后抽查稳定路由、内嵌教程链接与统一视觉表。"""
import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
LAB = ROOT / "main/MM_多模态决策实验室"


def test_mainline_and_optional_routes_share_navigation_and_search():
    home = (DIST / "index.html").read_text(encoding="utf-8")
    rows = re.findall(r'class="chapter-row" href="course/([^/]+)/"', home)
    assert [r for r in rows if r not in {"00", "mm"}] == [f"{n:02d}" for n in range(1, 12)]
    assert rows[:2] == ["00", "01"]
    assert rows[5:8] == ["05", "mm", "06"]
    for route in rows:
        assert (DIST / f"course/{route}/index.html").is_file()
    index = json.loads(
        (DIST / "assets/search-index.js").read_text(encoding="utf-8").removeprefix("window.SEARCH_INDEX=")[:-1]
    )
    entries = {entry["p"]: entry["b"] for entry in index}
    assert "会员额度" in entries["course/00"]
    assert "候选点击" in entries["course/mm"]
    ch00_html = (DIST / "course/00/index.html").read_text(encoding="utf-8")
    assert 'id="会员额度与-api-用量"' in ch00_html
    assert "TYPESAFE_API_KEY" in ch00_html
    assert ".env" in ch00_html
    assert "conda" in ch00_html
    assert 'id="视觉决策历史对照"' in (DIST / "course/mm/index.html").read_text(encoding="utf-8")
    assert "MM / 06 / 10" in home


def test_history_numbers_match_site_notebook_and_csv():
    site = (DIST / "course/mm/index.html").read_text(encoding="utf-8")
    notebook = json.loads((LAB / "M2b_ComputerUse.ipynb").read_text(encoding="utf-8"))
    lesson_text = "\n".join("".join(cell["source"]) for cell in notebook["cells"])
    with (LAB / "data/group_results.csv").open(encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["category"] == "V6"]
    for task, group in (("九宫格", rows[:3]), ("候选点击", rows[3:])):
        total = sum(int(row["questions"]) for row in group)
        counts = [sum(int(r[provider]) for r in group) for provider in ("jev", "openai", "google")]
        html = re.search(rf"<tr><td>V6 {task}</td>(.*?)</tr>", site, re.S)
        assert html and [int(v) for v in re.findall(r">([0-9]+)</td>", html[1])] == [total, *counts]
        row = next(line for line in lesson_text.splitlines() if line.startswith(f"| {task}（"))
        assert [int(n) for n in re.findall(rf"(\d+)/{total}", row)] == counts


def test_embedded_lesson_data_rewrites_relative_repo_links():
    for rel in ("dist/confidence/index.html", "dist/cookbooks/citation_check/index.html"):
        page = (ROOT / rel).read_text(encoding="utf-8")
        match = re.search(r'<script type="application/json" id="lesson-data">(.*?)</script>', page, re.S)
        assert match, f"missing lesson-data in {rel}"
        payload = json.loads(match.group(1))
        for cell in payload["cells"]:
            if cell["k"] == "md":
                assert 'href="../MAINTENANCE.md"' not in cell["h"], rel
                assert not re.search(r'href="(?!https?://|mailto:|#|/)[^"]*\.ipynb(?:#[^"]*)?"', cell["h"]), rel
