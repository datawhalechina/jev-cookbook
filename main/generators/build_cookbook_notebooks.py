#!/usr/bin/env python3
"""生成第四章（实战指南）18 篇 Cookbook 的实验 notebook（默认在线版 + offline/ 离线模拟版）。

每本 notebook 由四部分拼成，顺序固定：

    封面（cookbook_cover）
    → 共用的准备段（cookbook_prep：online 版仅含真实 API 客户端与助手；offline 版含离线替身）
    → cookbooks/cNN_*.py 里的 CELLS（online 版自动剥离离线示例数据与 ts.call 的离线参数）
    → 本次执行记录（cookbook_audit）

    python generators/build_cookbook_notebooks.py                       # 全部 18 篇（online + offline）
    python generators/build_cookbook_notebooks.py --variant online      # 只生成在线版
    python generators/build_cookbook_notebooks.py --variant offline     # 只生成离线版
    python generators/build_cookbook_notebooks.py 09 11                 # 只生成指定的几篇
"""
from __future__ import annotations

import argparse
import ast
import copy
import hashlib
import importlib
import re
import sys
from pathlib import Path

import nbformat as nbf

GENERATORS = Path(__file__).resolve().parent
sys.path.insert(0, str(GENERATORS))
from notebook_support import OFFLINE_ROOT, code, cookbook_audit, cookbook_cover, cookbook_prep, md  # noqa: E402,F401

ROOT = GENERATORS.parents[0]
OUT = ROOT / "04_实战指南"
OFFLINE_OUT = OFFLINE_ROOT / "04_实战指南"
COOKBOOKS = [
    "c01_consistency_noul", "c02_consistency_choice", "c03_parallel_questions", "c04_rerank",
    "c05_semantic_find", "c06_autoformat", "c07_function_calling", "c08_skill_suggestion",
    "c09_entity_alignment", "c10_rag_passages", "c11_citation_check", "c12_guardrails",
    "c13_sde_cascade", "c14_date_extraction", "c15_pre_parsed", "c16_hierarchical",
    "c17_feature_discovery", "c18_confidence",
]


def load(module_name: str):
    return importlib.import_module(f"cookbooks.{module_name}")


def _is_offline_only_cell(cell) -> bool:
    """判断一个单元是否只用于定义离线示例数据（基于 AST，不被注释误伤）。"""
    source = cell.source
    if cell.cell_type == "markdown":
        first = source.lstrip().splitlines()[0] if source.strip() else ""
        return (
            first.startswith("### 0.6")
            or ("离线示例" in first and "数据" in first)
            or ("离线示例" in first and len(source.splitlines()) <= 8)
            or ("离线示例" in source and "只在没有密钥" in source and len(source.splitlines()) <= 10)
        )
    if cell.cell_type != "code":
        return False
    if "ts.call(" in source:
        return False
    tree = ast.parse(source)
    has_offline_def = False
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and (
            node.id.startswith("OFFLINE")
            or node.id in {"fake_noul", "fake_choice", "fake_score", "spread"}
        ):
            has_offline_def = True
            break
    return has_offline_def


def _collect_offline_drop_lines(tree: ast.AST, lines: list[str]) -> set[int]:
    """收集仅用于构造本地 offline 字典的语句行号（含 if/else/for 分支内的语句及紧邻注释）。"""
    drop: set[int] = set()
    for node in ast.walk(tree):
        for attr in ("body", "orelse"):
            stmts_list = getattr(node, attr, None)
            if not isinstance(stmts_list, list):
                continue
            for stmt in stmts_list:
                if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1:
                    t = stmt.targets[0]
                    if isinstance(t, ast.Name) and t.id == "offline":
                        for ln in range(stmt.lineno, stmt.end_lineno + 1):
                            drop.add(ln)
                elif isinstance(stmt, (ast.If, ast.For)):
                    src_chunk = "".join(lines[stmt.lineno - 1:stmt.end_lineno])
                    if "offline[" in src_chunk and "ts.call(" not in src_chunk:
                        for ln in range(stmt.lineno, stmt.end_lineno + 1):
                            drop.add(ln)
    for ln in sorted(list(drop)):
        prev = ln - 1
        while prev >= 1 and lines[prev - 1].lstrip().startswith("#") and any(
            k in lines[prev - 1] for k in ("示例", "离线", "offline", "OFFLINE")
        ):
            drop.add(prev)
            prev -= 1
    return drop


def _strip_ts_call_offline_args(source: str) -> str:
    """把代码单元里的 ts.call(state, questions, ...) 改写为 ts.call(state, questions)，并移除本地 offline = ... 赋值。"""
    tree = ast.parse(source)
    lines = source.splitlines(keepends=True)

    # 1) 收集 ts.call(...) 的替换区间（按字符偏移从后往前替换）
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line))

    def to_offset(lineno: int, col: int) -> int:
        return offsets[lineno - 1] + len(lines[lineno - 1].encode("utf-8")[:col].decode("utf-8"))

    replacements: list[tuple[int, int, str]] = []
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "call"
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "ts"
            and (len(node.args) > 2 or node.keywords)
        ):
            start = to_offset(node.lineno, node.col_offset)
            end = to_offset(node.end_lineno, node.end_col_offset)
            a0 = source[to_offset(node.args[0].lineno, node.args[0].col_offset):
                        to_offset(node.args[0].end_lineno, node.args[0].end_col_offset)]
            a1 = source[to_offset(node.args[1].lineno, node.args[1].col_offset):
                        to_offset(node.args[1].end_lineno, node.args[1].end_col_offset)]
            if "\n" in a0 or "\n" in a1 or len(a0) + len(a1) > 80:
                line_indent = len(lines[node.lineno - 1]) - len(lines[node.lineno - 1].lstrip())
                pad = " " * (line_indent + 4)
                close_pad = " " * line_indent
                new_call = f"ts.call(\n{pad}{a0},\n{pad}{a1},\n{close_pad})"
            else:
                new_call = f"ts.call({a0}, {a1})"
            replacements.append((start, end, new_call))

    updated = source
    for start, end, new_text in sorted(replacements, key=lambda x: x[0], reverse=True):
        updated = updated[:start] + new_text + updated[end:]

    # 2) 删除仅用于构造本地 offline 字典的语句行
    tree2 = ast.parse(updated)
    lines2 = updated.splitlines(keepends=True)
    drop2 = _collect_offline_drop_lines(tree2, lines2)
    if drop2:
        updated = "".join(line for idx, line in enumerate(lines2, 1) if idx not in drop2)

    # 3) 清理 c03 中的 TS.offline / OFFLINE_NOTE 与仅描述离线示例的单行注释
    if "TS.offline" in updated or "OFFLINE_NOTE" in updated:
        updated = updated.replace("None if TS.offline else response.usage.input_tokens", "response.usage.input_tokens")
        updated = re.sub(r'OFFLINE_NOTE = "[^"]*" if TS\.offline else ""\n?', "", updated)
        updated = updated.replace("{OFFLINE_NOTE}", "")
    cleaned_lines = []
    for line in updated.splitlines():
        stripped = line.lstrip()
        if stripped.startswith("#") and ("示例按" in stripped or "ts.call 报告" in stripped or "离线示例" in stripped or "没有示例的路径" in stripped):
            continue
        cleaned_lines.append(line)
    updated = "\n".join(cleaned_lines).strip()
    compile(updated, "<cookbook-online>", "exec")
    return updated


def online_cells(cells):
    """从通用 CELLS 派生出干净的在线版单元列表。"""
    result = []
    for raw in cells:
        if _is_offline_only_cell(raw):
            continue
        cell = copy.deepcopy(raw)
        if cell.cell_type == "code":
            cell.source = _strip_ts_call_offline_args(cell.source)
        result.append(cell)
    return result


def compose(module_name: str, variant: str = "online"):
    """拼出一本 notebook（内存对象，不写文件）。"""
    if variant not in {"online", "offline"}:
        raise ValueError(f"variant 只能是 online 或 offline：{variant!r}")
    spec = load(module_name)
    body = online_cells(spec.CELLS) if variant == "online" else [copy.deepcopy(c) for c in spec.CELLS]
    cells = [
        md(cookbook_cover(spec, variant=variant)),
        *cookbook_prep(variant=variant, filename=spec.FILENAME),
        *body,
        *cookbook_audit(variant=variant),
    ]
    for index, cell in enumerate(cells):
        cell.id = hashlib.sha256(f"cookbook:{variant}:{spec.FILENAME}:{index}:{cell.source}".encode()).hexdigest()[:12]
    nb = nbf.v4.new_notebook(cells=cells)
    nb.metadata["kernelspec"] = {"display_name": "Python 3", "language": "python", "name": "python3"}
    nb.metadata["language_info"] = {"name": "python", "pygments_lexer": "ipython3"}
    nb.metadata["jev_cookbook"] = {"generator": "generators/build_cookbook_notebooks.py",
                                   "variant": variant,
                                   "content": f"generators/cookbooks/{module_name}.py"}
    return spec, nb


def build(module_name: str, variant: str = "online") -> Path:
    """生成并写入 04_实战指南/（在线）或 offline/04_实战指南/（离线），返回路径。"""
    spec, nb = compose(module_name, variant=variant)
    out_dir = OFFLINE_OUT if variant == "offline" else OUT
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{spec.FILENAME}.ipynb"
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        nbf.write(nb, handle)
    return path


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant", choices=["online", "offline", "both"], default="both")
    parser.add_argument("only", nargs="*", help="可选：只生成指定编号（如 09 11）")
    args = parser.parse_args(argv)
    variants = ["online", "offline"] if args.variant == "both" else [args.variant]
    for variant in variants:
        for name in COOKBOOKS:
            if args.only and name[1:3] not in args.only:
                continue
            path = build(name, variant=variant)
            print(f"[{variant}] {path.name}")


if __name__ == "__main__":
    main()
