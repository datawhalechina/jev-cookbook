"""在干净内核里执行第四章的 18 本 Cookbook；离线预览单独存放，真实验收拒绝回退。"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

import nbformat
from jupyter_client import KernelManager
from nbclient import NotebookClient

from build_cookbook_notebooks import COOKBOOKS, load
from execute_foundations_notebooks import assert_no_key
from notebook_support import COOKBOOK_LIVE_STATUS, PENDING_STATUS

ROOT = Path(__file__).resolve().parents[1]
OFFICIAL = ROOT / "04_实战指南"
VALIDATION = ROOT / "validation"
OFFLINE_HEADER = "# 离线预览：内置示例，不是 Jev 实测\n\n"
OFFLINE_MARKER = "离线示例"


def stream_text(cell):
    """一格的全部标准输出；文件里的 text 可能是按行拆开的列表。"""
    parts = []
    for output in cell.outputs:
        if output.output_type == "stream":
            text = output.get("text", "")
            parts.append("".join(text) if isinstance(text, list) else str(text))
    return "".join(parts)


def get_audit(nb):
    cells = [c for c in nb.cells if "execution-audit" in c.metadata.get("tags", [])]
    if len(cells) != 1:
        raise ValueError("缺少唯一的执行记录")
    audit = json.loads(stream_text(cells[0]))
    if audit["kind"] != "jev_cookbook_execution_audit":
        raise ValueError("执行记录类型不匹配")
    return audit


def code_text(nb):
    return "\n".join(str(c.get("outputs", [])) for c in nb.cells if c.cell_type == "code")


def execute_one(module_name: str, mode: str, key: str) -> dict:
    spec = load(module_name)
    source = (ROOT / "offline" / "04_实战指南" / f"{spec.FILENAME}.ipynb") if mode == "offline" else (OFFICIAL / f"{spec.FILENAME}.ipynb")
    nb = nbformat.read(source, as_version=4)
    for cell in nb.cells:
        if cell.cell_type == "code":
            cell.outputs = []
            cell.execution_count = None
    env = os.environ.copy()
    if mode == "offline":
        env.pop("TYPESAFE_API_KEY", None)
    # 内核与执行器使用同一个 Python；工作目录是空的，验证 notebook 不依赖本地文件。
    started = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="jev-kernel-") as workdir:
        env["IPYTHONDIR"] = str(Path(workdir) / "ipython")
        env["JUPYTER_RUNTIME_DIR"] = str(Path(workdir) / "runtime")
        manager = KernelManager(kernel_name="python3")
        manager.kernel_spec.argv = [sys.executable, "-m", "ipykernel_launcher", "-f", "{connection_file}"]
        runner = NotebookClient(nb, km=manager, timeout=180, startup_timeout=30,
                                allow_errors=False, resources={"metadata": {"path": workdir}})
        try:
            runner.execute(env=env)
        finally:
            if manager.has_kernel:
                manager.shutdown_kernel(now=True)
            manager.cleanup_resources()
    seconds = round(time.perf_counter() - started, 1)
    nbformat.validate(nb)
    if any(output.output_type == "error" for c in nb.cells if c.cell_type == "code" for output in c.outputs):
        raise ValueError("发现错误输出")
    audit = get_audit(nb)
    if mode == "live":
        if audit["mode"] != "live" or not audit["real_calls"]:
            raise ValueError("真实验收没有真实请求，或中途退回了离线示例")
        if OFFLINE_MARKER in code_text(nb):
            raise ValueError("真实执行的输出含离线示例标记")
        destination = source
        # 封面上的验证状态是生成器写出的待验收文字；真实执行后在这里改写，正文仍来自生成器。
        if PENDING_STATUS not in nb.cells[0].source:
            raise ValueError("封面缺少待验收状态，无法标记为已执行")
        nb.cells[0].source = nb.cells[0].source.replace(PENDING_STATUS, COOKBOOK_LIVE_STATUS)
    else:
        if audit["mode"] != "offline" or audit["real_calls"]:
            raise ValueError("离线执行不应发起真实调用")
        destination = source
    serialized = nbformat.writes(nb)
    assert_no_key(serialized, key)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(serialized, encoding="utf-8", newline="\n")
    return {"notebook": source.name, "generator": f"generators/cookbooks/{module_name}.py",
            "file": str(destination.relative_to(ROOT)).replace("\\", "/"), "seconds": seconds,
            "code_cells": sum(c.cell_type == "code" for c in nb.cells), **audit}


def saved_rows(report_path, mode, replaced):
    """已有的记录里，这次不重跑的那些行（按两位编号）。只执行几本时，其余各本的记录原样保留。"""
    if not report_path.exists():
        return {}
    try:
        previous = json.loads(report_path.read_text(encoding="utf-8"))
        rows = previous["notebooks"] if previous["mode"] == mode else []
    except (ValueError, KeyError, TypeError):
        return {}
    return {row["notebook"][:2]: row for row in rows if row["notebook"][:2] not in replaced}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["offline", "live"], default="live")
    parser.add_argument("--notebook", action="append", choices=[name[1:3] for name in COOKBOOKS],
                        help="只执行指定的几本（两位编号），可以重复；其余各本的记录保留")
    args = parser.parse_args(argv)
    key = os.environ.get("TYPESAFE_API_KEY", "")
    if args.mode == "live" and not key:
        parser.error("未配置 TYPESAFE_API_KEY；没有执行或改写任何 Notebook。可先用 --mode offline。")
    selected = [name for name in COOKBOOKS if not args.notebook or name[1:3] in args.notebook]
    report_path = VALIDATION / f"cookbooks-{args.mode}.json"
    report_path.parent.mkdir(exist_ok=True)
    rows = saved_rows(report_path, args.mode, {name[1:3] for name in selected})
    failure = None
    for name in selected:
        print(f"执行 {name}（{args.mode}）", flush=True)
        try:
            row = execute_one(name, args.mode, key)
        except Exception as error:
            # 不把可能含认证上下文的异常字符串写入报告。
            failure = {"notebook": name, "type": type(error).__name__}
            print(f"执行失败：{type(error).__name__}；请在本地检查这一本，未保存本次失败的输出。", file=sys.stderr)
            break
        rows[name[1:3]] = row
        print(f"  {row['file']}  mode={row['mode']}  real_calls={row['real_calls']}  input_tokens={row['input_tokens']}",
              flush=True)
    complete = [name[1:3] for name in COOKBOOKS if name[1:3] in rows] == [name[1:3] for name in COOKBOOKS]
    if failure:
        status = "failed"
    elif not complete:
        status = "partial"
    else:
        status = ("offline_verified_live_pending" if args.mode == "offline"
                  else "live_executed_manual_review_pending")
    report = {"generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "mode": args.mode,
              "status": status, "notebooks": [rows[name[1:3]] for name in COOKBOOKS if name[1:3] in rows]}
    if failure:
        report["failure"] = failure
    serialized = json.dumps(report, ensure_ascii=False, indent=2)
    assert_no_key(serialized, key)
    report_path.write_text(serialized + "\n", encoding="utf-8", newline="\n")
    print(f"记录：{report_path}")
    return 1 if failure else 0


if __name__ == "__main__":
    raise SystemExit(main())
