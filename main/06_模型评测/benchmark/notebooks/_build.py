"""Build the two chapter-6 notebooks from one source.

    notebooks/laya_vs_jev.ipynb          the benchmark project's own copy
    ../01_模型评测.ipynb                  the chapter copy: a chapter header on top of the same body

Both bodies are the same cells, so the project-location logic, the task-bank
preparation and the reading rules cannot drift apart between the two entry
points. Output paths are relative to this file; run it from any directory:

    python notebooks/_build.py
"""

from __future__ import annotations

import nbformat as nbf
from pathlib import Path

PROJ = Path(__file__).resolve().parents[1]
CHAPTER_NOTEBOOK = PROJ.parent / "01_模型评测.ipynb"
PROJECT_NOTEBOOK = PROJ / "notebooks" / "laya_vs_jev.ipynb"


def md(text):
    return nbf.v4.new_markdown_cell(text.strip())


def code(text):
    return nbf.v4.new_code_cell(text.strip())


CHAPTER_HEADER = """
# 06 · 模型评测：Laya vs Jev（JevBench 式基准）

> 本册源自 [Micheal024 的 PR #6](https://github.com/datawhalechina/jev-cookbook/pull/6)，配套评测框架在 [`benchmark/`](benchmark/)。
> 入口与评分传递按 2026-12-13 的复审意见修订。两本 Notebook（本册与 [`benchmark/notebooks/laya_vs_jev.ipynb`](benchmark/notebooks/laya_vs_jev.ipynb)）由同一个 [`_build.py`](benchmark/notebooks/_build.py) 生成，正文逐格相同。

本章回答一个问题：**怎么公平地评测一个判断模型？** 用 JevBench 风格的基准（231 道公开题：48 易 + 72 原版 + 111 难），同一套题分别跑本地 Laya 与真实 Jev：先看覆盖率、准确率与参照基线，再看 Brier、ECE，最后才是四个轴和综合分——并强调评测纪律：无重试、无回退、不修补答案、预算记账。

运行环境见仓库 `main/README.md`。**默认整本不联网**：题库由仓库内的三档原始题现场生成并校验，分析部分读取仓库自带的运行归档。只有把第 5 节的开关显式打开，才会对 Jev（以及在线时的 Laya）发起真实请求。
"""

COVER = """
# Laya vs Jev — JevBench 评测（本地笔记本）

> 工程目录：`main/06_模型评测/benchmark/`。从仓库根、`main/`、本章目录或 `benchmark/` 启动都会自动定位。
> 题目集：JevBench v1.1 + v1.2 公开题（共 **231** 道 = easy 48 + original 72 + hard 111，MIT）。
> 模型：**Jev**（TypeSafe API，请求 `jev-latest`，实际版本以响应里的 `model` 为准）；本地 **Laya** 是可选对照，需要第十章的本机服务在线。

这本笔记本分两段：

1. **默认段（不联网、不花额度）**：定位工程 → 生成并校验题库 → 用 mock 走通「预留 → 调用 → 结算 → 判分 → 汇总」→ 读已有的运行归档，算覆盖率、准确率、Brier、ECE 和参照基线。
2. **实时段（显式开启，第 5 节）**：对 Jev 以及在线时的 Laya 重新跑 231 题。

读数顺序：**先看有效覆盖率和全题正确产出，再看只在有效回答上计算的条件准确率，最后才看四个轴和综合分。** 一个只答了前 50 题的模型，可以同时做到「条件准确率 100%」和「全题正确产出约 22%」。
"""

LOCATE = r'''
import json, os, platform, shutil, subprocess, sys, time
from pathlib import Path

def is_project(candidate):
    return (candidate / "llm_eval" / "__init__.py").is_file() and (candidate / "tasks" / "easy.jsonl").is_file()

def find_project(start):
    """从 start 逐级向上找评测工程：同时含 llm_eval/ 与 tasks/ 的目录。"""
    for base in [start, *start.parents]:
        for candidate in (base, base / "benchmark",
                          base / "06_模型评测" / "benchmark",
                          base / "main" / "06_模型评测" / "benchmark"):
            if is_project(candidate):
                return candidate.resolve()
    raise FileNotFoundError(
        "找不到评测工程目录。请在 jev-cookbook 仓库内启动 Jupyter，"
        "或用环境变量 JEV_EVAL_PROJECT 指向 main/06_模型评测/benchmark")

# 从仓库根、main/、本章目录或 benchmark/ 启动都能自动定位；工作目录在仓库之外时用 JEV_EVAL_PROJECT 指定。
START = Path.cwd()
PROJ = Path(os.environ["JEV_EVAL_PROJECT"]).resolve() if os.environ.get("JEV_EVAL_PROJECT") else find_project(START)
assert is_project(PROJ), f"{PROJ} 不是评测工程目录（需要 llm_eval/ 与 tasks/）"
os.chdir(PROJ)                    # 下文的相对路径（tasks/、runs/）都以工程目录为基准
sys.path.insert(0, str(PROJ))     # 让 import llm_eval 指向工程内的这一份

# .env 只补进程里还没有的变量，不回显内容；已经设置的 TYPESAFE_API_KEY 优先。
env_file = PROJ / ".env"
if env_file.exists():
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))

print("启动目录:", START)
print("工程目录:", PROJ)
print("Python:", platform.python_version(), "|", platform.platform())
print("TYPESAFE_API_KEY:", "已设置" if os.environ.get("TYPESAFE_API_KEY") else "未设置")
'''

PROBE = r'''
import urllib.request

LAYA_URL = "http://127.0.0.1:8811"

def laya_get(path):
    with urllib.request.urlopen(LAYA_URL + path, timeout=3) as response:
        return json.loads(response.read())

# Laya 是第十章的本地模型。探活失败不算错误：没有它时只跑 Jev 和 mock。
LAYA_ALIVE = False
try:
    print("Laya /healthz:", laya_get("/healthz"))
    print("Laya /v1/models:", laya_get("/v1/models"))
    LAYA_ALIVE = True
except Exception as error:
    print("Laya 服务不在线:", type(error).__name__)
    print("  需要 Laya 对照时，先按第十章启动本地服务；下面的分析不依赖它。")

from llm_eval.adapters import PROVIDERS, get_adapter
from llm_eval.adapters.typesafe import _build_request
from llm_eval.task import dataset_hash, load_tasks
from llm_eval.summarize import load_results, public_export
from llm_eval.multi_config import MultiRunConfig, RunnerConfig
from llm_eval.multi_runner import run_multi
from llm_eval.runner import run as runner_run

print("llm_eval 可用，适配器:", sorted(PROVIDERS))
'''

TASK_BANK = r'''
TASKS_FILE = PROJ / "tasks" / "public_all.jsonl"
if not TASKS_FILE.exists():
    # 合并后的题库不入库。直接拼接三档原始文件会缺 question_type 等字段，
    # 所以由脚本逐档转换、按 easy → original → hard 合并，再校验题数和 ID。
    subprocess.run([sys.executable, str(PROJ / "scripts" / "prepare_public_tasks.py")], check=True)

tasks = load_tasks(str(TASKS_FILE))
ids = [t.id for t in tasks]
assert len(tasks) == 231 and len(set(ids)) == 231, "题库应为 231 道且 ID 唯一"
print(f"题目数 {len(tasks)}，唯一 ID {len(set(ids))}，dataset_hash {dataset_hash(tasks)[:16]}…")

from collections import Counter
print("按难度:", dict(Counter(t.id.split("-")[0] for t in tasks)))
print("按题型:", dict(Counter(t.question_type for t in tasks)))
print("按 family（前 8 个）:", dict(Counter(t.family for t in tasks).most_common(8)))

# 判据是题目的一部分，适配器原样发送：Score 是有序的等级说明，Noul 是「真 / 假」各自的意思，Choice 是「选项 → 说明」。
# 把判据换成裸标签会改变模型被问的问题，所以这里不做那种替换。
example = next(t for t in tasks if t.question_type == "score")
request = _build_request(example, "jev-latest")
print("\n--- 一道 Score 题发给模型的问法 ---")
print("state:", json.dumps(request["state"], ensure_ascii=False))
print(json.dumps(request["questions"]["q"], ensure_ascii=False, indent=2))
'''

MOCK_SMOKE = r'''
# 每种题型各取一道，用 mock 走通整条链路。mock 不联网，答案由构造方式决定。
# 产物写在不入库的 _tmp/ 下，重跑不会改动仓库里的运行归档。
SCRATCH = PROJ / "runs" / "notebook-demo" / "_tmp"
shutil.rmtree(SCRATCH / "mock-smoke", ignore_errors=True)

by_type = {}
for task in tasks:
    by_type.setdefault(task.question_type, task)
smoke_tasks = list(by_type.values())

mock = get_adapter(name="mock", model="perfect")   # 把全部概率放在金标上
mock.latency_s = 0
smoke = runner_run(tasks=smoke_tasks, adapter=mock,
                   ledger_path=str(SCRATCH / "mock-smoke/ledger.jsonl"), cap_usd=1.0,
                   out_path=str(SCRATCH / "mock-smoke/results.jsonl"), raw_dir=None,
                   price_in_per_m=0.0, price_out_per_m=0.0, runner_name="mock-perfect", verbose=False)
smoke_summary = public_export(smoke, smoke_tasks)
print("smoke 题:", [t.id for t in smoke_tasks])
print({key: smoke_summary[key] for key in
       ("n_valid", "n_correct", "accuracy", "valid_coverage", "all_task_accuracy", "cost_usd_total")})
'''

BASELINES = r'''
# 参照基线只由题集决定。换一个被测模型，模型的数字会变，这些参照不会变。
shutil.rmtree(SCRATCH / "mock-uniform", ignore_errors=True)
uniform = get_adapter(name="mock", model="uniform")   # 每个选项等概率；并列时判分器取字典序最小的标签
uniform.latency_s = 0
mock_results = runner_run(tasks=tasks, adapter=uniform,
                          ledger_path=str(SCRATCH / "mock-uniform/ledger.jsonl"), cap_usd=1.0,
                          out_path=str(SCRATCH / "mock-uniform/results.jsonl"), raw_dir=None,
                          price_in_per_m=0.0, price_out_per_m=0.0, runner_name="mock-uniform", verbose=False)
mock_summary = public_export(mock_results, tasks)
reference = mock_summary["reference_baselines"]
constant = reference["constant_in_sample"]

print("与被测模型无关的参照（231 道）")
print(f"  各 family 众数的样本内频率          {mock_summary['majority_class_accuracy']:.4f}")
print(f"    其中 {reference['majority_mode_not_selectable']} 道题的选项里没有该 family 的众数：")
print( "    它描述标签分布，不能照此预测，也不是准确率下限。")
print(f"  按 (family, 标签集) 分组的常量预测    {constant['correct']}/{constant['n']}"
      f"（样本内拟合 {constant['n_groups']} 组，覆盖率 {constant['coverage']:.2f}；换到独立题集会下降）")
print(f"  逐题均匀随机                        {reference['uniform_random_accuracy']:.4f}")
print()
print(f"对照：均匀 mock 的条件准确率          {mock_summary['accuracy']:.4f}")
print("  它与「逐题均匀随机」不相等：mock 每题都给同一个并列分布，判分器固定选字典序最小的标签，而不是随机抽样。")
'''

LIVE = r'''
# 默认关闭。开启方式二选一：把 RUN_LIVE 改成 True，或在启动 Jupyter 的进程里设置 JEV_EVAL_RUN_LIVE=1。
# 开启后 Jev 约 231 次请求；按 $0.042 / 百万输入 token 计通常不到 0.05 美元，以实际用量为准。
RUN_LIVE = os.environ.get("JEV_EVAL_RUN_LIVE", "0") == "1"
RUN_ID = "jev-native-" + time.strftime("%Y%m%d")   # 同一天重跑会续跑，不重发已完成的题
SELF_HOSTED_PRICE = (0.0, 0.0)                      # 自托管是「已知的零价」，与「价格未知」（None）不同

runners = []
if LAYA_ALIVE:
    runners.append(RunnerConfig(name="laya-local", adapter="laya_local", model="laya-multilingual", key_env="",
                                price_in_per_m=SELF_HOSTED_PRICE[0], price_out_per_m=SELF_HOSTED_PRICE[1]))
if os.environ.get("TYPESAFE_API_KEY"):
    runners.append(RunnerConfig(name="jev", adapter="typesafe", model="jev-latest", key_env="TYPESAFE_API_KEY",
                                price_in_per_m=0.042, price_out_per_m=0.0))

if not RUN_LIVE:
    print("实时段未开启（RUN_LIVE=False）。后面的分析读取 runs/notebook-demo 下已有的运行归档。")
elif not runners:
    print("没有可用的实时模型：需要 TYPESAFE_API_KEY（Jev）或在线的 Laya 服务。")
else:
    # runner 逐题打印进度（每题两三行）。完整日志写进本轮目录下的 run-live.log（不入库），这里只看汇总。
    import contextlib
    log_path = PROJ / "runs" / "notebook-demo" / RUN_ID / "run-live.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with open(log_path, "a", encoding="utf-8") as log, contextlib.redirect_stdout(log):
        manifest = run_multi(MultiRunConfig(
            run_id=RUN_ID, tasks_path=str(TASKS_FILE), cap_usd=2.0, delay_s=0.2,
            out_root="runs/notebook-demo", runners=runners))
    for entry in manifest["runners"]:
        counts = {key: entry.get(key) for key in ("n_ok", "n_invalid", "n_error", "n_unattempted")}
        results_path = Path(entry["dir"]) / "results.jsonl"
        if all(value is None for value in counts.values()) and results_path.is_file():
            # 续跑时这一轮没有发请求，清单里不带计数：从逐题记录里数出来。
            from collections import Counter
            tally = Counter(json.loads(line)["status"]
                            for line in results_path.read_text(encoding="utf-8").splitlines() if line.strip())
            counts = {f"n_{status}": tally.get(status, 0) for status in ("ok", "invalid", "error", "unattempted")}
        print(entry["name"], entry["status"], counts, entry.get("reason") or "")
    print("完整进度日志:", log_path)
'''

SUMMARIZE = r'''
# 运行目录：runs/notebook-demo/real/ 下是仓库自带的归档；其余子目录是实时段每一轮的产物。
LIVE_ROOT = PROJ / "runs" / "notebook-demo"
RUN_NOTES = {
    "real/jev": ("2026-09 归档：修复前的适配器（Score 判据被换成数字、分布由本地重建）；"
                 "第 122 题的实际计费高于按 2000 token 估算的预留额，账本停止，其后 110 题未尝试"),
    "real/laya-local": "2026-09 归档：Laya 服务未启动，前 20 次请求连接被拒后停止",
}

run_dirs = sorted(path for path in (LIVE_ROOT / "real").iterdir() if (path / "results.jsonl").is_file())
for round_dir in sorted(path for path in LIVE_ROOT.iterdir()
                        if path.is_dir() and path.name not in {"real", "multi", "_tmp"}):
    run_dirs += sorted(path for path in round_dir.iterdir() if (path / "results.jsonl").is_file())

summaries = {}
for run_dir in run_dirs:
    label = run_dir.relative_to(LIVE_ROOT).as_posix()
    summaries[label] = public_export(
        load_results(str(run_dir / "results.jsonl")), tasks,
        run_meta={"run": label, "note": RUN_NOTES.get(label, "实时段产物")})
    print(f"已读取 {label}：{summaries[label]['run_meta']['note']}")
assert summaries, f"{LIVE_ROOT} 下没有运行归档"
'''

TABLE = r'''
def show(value, spec=".4f"):
    """None 打成 n/a：未知的延迟、成本或分数不能显示成 0。"""
    return "n/a" if value is None else format(value, spec)

header = f"{'运行':<22}{'有效/231':>9}{'正确/231':>9}{'条件准确率':>11}{'全题正确':>10}{'Brier':>8}{'ECE':>8}{'p50 秒':>8}{'成本/千题':>11}{'综合分':>9}"
print(header)
print("-" * len(header.expandtabs()))
for label, s in summaries.items():
    result = s["jevbench_score"]
    print(f"{label:<22}{s['n_valid']:>9}{s['n_correct']:>9}{show(s['accuracy']):>11}{show(s['all_task_accuracy']):>10}"
          f"{show(s['brier'], '.3f'):>8}{show(s['ece'], '.3f'):>8}{show(s['p50_s'], '.3f'):>8}"
          f"{show(result['cost_usd_per_1k'], '.4f'):>11}{show(result['score'], '.1f'):>9}")

first = summaries[next(iter(summaries))]
print()
print("参照（与模型无关）：各 family 众数的样本内频率", show(first["majority_class_accuracy"]),
      "| 逐题均匀随机", show(first["reference_baselines"]["uniform_random_accuracy"]))
'''

CHARTS = r'''
import numpy as np
from matplotlib import font_manager
import matplotlib.pyplot as plt

# 图里有中文：有中文字体就用，没有就退回英文标签，避免显示成方框。
def pick_cjk_font():
    installed = {font.name for font in font_manager.fontManager.ttflist}
    for name in ("Microsoft YaHei", "PingFang SC", "Hiragino Sans GB", "Noto Sans CJK SC",
                 "Source Han Sans SC", "WenQuanYi Micro Hei"):
        if name in installed:
            return name
    return None

cjk_font = pick_cjk_font()
if cjk_font:
    plt.rcParams["font.sans-serif"] = [cjk_font, "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
SEGMENTS = (("correct", "答对", "correct", "#2a9d8f"),
            ("wrong", "有效但答错", "valid, wrong", "#e9c46a"),
            ("invalid", "无效或出错", "invalid / error", "#e76f51"),
            ("rest", "未尝试或无记录", "not attempted / no record", "#c8c8c8"))
COVERAGE_TITLE = "231 道题各自的去向：先看覆盖，再看分数" if cjk_font else "Where the 231 tasks went: coverage before scores"
AXES_TITLE = "四个轴（0–100），未知记 n/a" if cjk_font else "Four axes (0-100), unknown shown as n/a"

labels = list(summaries)
chart_dir = SCRATCH / "charts"
chart_dir.mkdir(parents=True, exist_ok=True)

def outcome_counts(summary):
    """231 道题分成四类，合计恰好是题集大小。"""
    wrong = summary["n_valid"] - summary["n_correct"]
    invalid = summary["n_results"] - summary["n_unattempted"] - summary["n_valid"]
    return [summary["n_correct"], wrong, invalid, len(tasks) - summary["n_correct"] - wrong - invalid]

# 图 1：每一轮运行里 231 道题的去向。
counts = [outcome_counts(summaries[label]) for label in labels]
fig, ax = plt.subplots(figsize=(9, 0.9 * len(labels) + 1.8))
left = [0] * len(labels)
for index, (_, label_zh, label_en, color) in enumerate(SEGMENTS):
    sizes = [count[index] for count in counts]
    ax.barh(labels, sizes, left=left, color=color, label=label_zh if cjk_font else label_en)
    for row, (size, start) in enumerate(zip(sizes, left)):
        if size >= 14:
            ax.text(start + size / 2, row, str(size), ha="center", va="center", fontsize=8)
    left = [start + size for start, size in zip(left, sizes)]
ax.invert_yaxis()
ax.set_xlim(0, len(tasks))
ax.set_xlabel(COVERAGE_TITLE)
ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=4, frameon=False)
fig.tight_layout()
fig.savefig(chart_dir / "coverage.png", dpi=120)
plt.show()

# 图 2：四个轴。某轴未知时画 0 高度并标 n/a，不参与综合分。
AXES_ORDER = ("intelligence", "calibration", "speed", "cost")
fig, ax = plt.subplots(figsize=(9, 3.4))
width = 0.8 / len(labels)
for row, label in enumerate(labels):
    result = summaries[label]["jevbench_score"]
    positions = np.arange(len(AXES_ORDER)) + row * width
    values = [result["axes"][name] for name in AXES_ORDER]
    ax.bar(positions, [value or 0 for value in values], width=width * 0.92, label=label)
    for position, value in zip(positions, values):
        ax.text(position, (value or 0) + 2, "n/a" if value is None else f"{value:.0f}", ha="center", fontsize=8)
ax.set_xticks(np.arange(len(AXES_ORDER)) + width * (len(labels) - 1) / 2)
ax.set_xticklabels(AXES_ORDER)
ax.set_ylim(0, 114)
ax.set_title(AXES_TITLE)
ax.legend(frameon=False)
fig.tight_layout()
fig.savefig(chart_dir / "axes.png", dpi=120)
plt.show()
print("图已保存到", chart_dir)
'''

AXES = r'''
print(f"{'运行':<22}" + "".join(f"{name:>14}" for name in AXES_ORDER) + f"{'综合分':>9}   缺失的轴")
for label, s in summaries.items():
    result = s["jevbench_score"]
    print(f"{label:<22}" + "".join(f"{show(result['axes'][name], '.1f'):>14}" for name in AXES_ORDER)
          + f"{show(result['score'], '.1f'):>9}   {', '.join(result['axes_missing']) or '无'}")
print()
for label, s in summaries.items():
    result = s["jevbench_score"]
    print(f"{label}: 每千题成本 {show(result['cost_usd_per_1k'], '.5f')} 美元"
          f"（{s['cost_unknown_rows']} 行价格未知）；随机基线 {show(result['chance_baseline'], '.3f')}"
          + ("；已应用低 Intelligence 折扣" if result["intelligence_penalty_applied"] else ""))
'''

FAILURES = r'''
task_by_id = {t.id: t for t in tasks}
for label, s in summaries.items():
    rows = load_results(str(LIVE_ROOT / label / "results.jsonl"))
    wrong = [r for r in rows if r.get("correct_value") is False]
    errored = [r for r in rows if r.get("status") == "error"]
    stop_reasons = {}
    for row in rows:
        if row.get("stop_reason"):
            stop_reasons[row["stop_reason"]] = stop_reasons.get(row["stop_reason"], 0) + 1
    print(f"--- {label}：可评分 {s['n_scorable']}，答错 {len(wrong)}，出错 {len(errored)}，未尝试 {s['n_unattempted']}，"
          f"停止原因 {stop_reasons or '无'} ---")
    for row in wrong[:3]:
        task = task_by_id[row["task_id"]]
        predicted = max(row["probs"], key=row["probs"].get) if row.get("probs") else "-"
        state = task.state.get("text", json.dumps(task.state, ensure_ascii=False))[:60]
        print(f"  [{task.id}] 金标 {task.expected!r}，预测 {predicted!r}，state: {state!r}")
    for row in errored[:3]:
        print(f"  [{row['task_id']}] 请求失败：{str(row.get('error'))[:110]}")
    print()

print("=== 清理 ===")
# 这本笔记本不启动任何后台服务，所以没有需要结束的进程。
# 用 scripts/start_laya_serve.sh 启动过 Laya 的话，请用 scripts/stop_laya_serve.sh 结束它：
# 只结束自己启动的进程，不去动来历不明的 PID。
print("本会话没有启动后台服务，无需清理。")
'''


def build():
    body = [
        md(COVER),
        code(LOCATE),
        md("## 1. 环境探针：Laya 服务、密钥与评测框架"),
        code(PROBE),
        md("## 2. 题库：现场生成、校验，并看一道题是怎样发给模型的"),
        code(TASK_BANK),
        md("## 3. 用 mock 走通链路（不联网）"),
        code(MOCK_SMOKE),
        md("## 4. 参照基线：与被测模型无关的数字"),
        code(BASELINES),
        md("## 5. 实时运行（默认关闭）\n\n"
           "开启后每一轮写进 `runs/notebook-demo/<RUN_ID>/<runner>/`：`results.jsonl` 逐题记录、`ledger.jsonl` "
           "预算账本、`raw/` 原始请求与响应（不入库）。runner 不重试、不换模型、不修补答案；401 / 429 或连续 "
           "20 个基础设施错误即停止，余下的题记为「未尝试」，仍留在 231 题的分母里。每题发出前，账本按适配器"
           "对这条请求给出的 token 上界预留费用，返回后按实际用量结算；实际计费高于预留额时账本停止运行"
           "（`settlement_exceeded_reservation`），这是预算的最后一道闸，不要靠调高上限绕过它。"),
        code(LIVE),
        md("## 6. 汇总每个运行目录\n\n"
           "`accuracy` 只在可评分的回答上计算；`valid_coverage` 和 `all_task_accuracy` 以全部 231 道题为分母。"
           "`cost_usd_total` 只累加已知价格的部分，`cost_unknown_rows` 说明还有多少行价格未知。"),
        code(SUMMARIZE),
        md("## 7. 读数：先覆盖，再准确率，最后才是综合分\n\n"
           "`runs/notebook-demo/real/` 下的两份归档来自修复前的运行，只用来说明读数方法：`real/jev` 只答了前 121 题，"
           "它的条件准确率只在答过的题上计算，不能与跑满 231 题的行直接比较；`real/laya-local` 没有一条有效回答，"
           "准确率、延迟和综合分因此都是 n/a，而不是 0 或 100。"),
        code(TABLE),
        code(CHARTS),
        md("## 8. 四个轴与综合分\n\n"
           "本地综合分是**教学简化分**：四个轴取等权几何平均，Intelligence 低于 50 时再乘 (Intelligence / 50)²，"
           "合成方式参考上游 JevBench v1.3.0。它与官方榜单不是同一个数：上游按分层校正随机基线、用目标分布拟合"
           "校准轴、速度轴同时计入 p50 与 p95，并在 v1.4.0 改成了调和平均；公开的 231 题也不含密封题。"
           "**任何一轴未知时综合分记为 n/a，不参与排名**，已有的轴仍列出来供诊断。"),
        code(AXES),
        md("## 9. 失败抽样与清理"),
        code(FAILURES),
    ]
    metadata = {
        "kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
        "language_info": {"name": "python"},
    }

    notebook = nbf.v4.new_notebook()
    notebook.cells = body
    notebook.metadata = dict(metadata)
    nbf.validate(notebook)

    chapter = nbf.v4.new_notebook()
    chapter.cells = [md(CHAPTER_HEADER), *body]
    chapter.metadata = dict(metadata, jev_cookbook={
        "chapter": "evaluation", "generated_by": "benchmark/notebooks/_build.py"})
    nbf.validate(chapter)

    PROJECT_NOTEBOOK.parent.mkdir(parents=True, exist_ok=True)
    nbf.write(notebook, str(PROJECT_NOTEBOOK))
    nbf.write(chapter, str(CHAPTER_NOTEBOOK))
    print(f"wrote {PROJECT_NOTEBOOK}  ({len(body)} cells)")
    print(f"wrote {CHAPTER_NOTEBOOK}  ({len(chapter.cells)} cells)")


if __name__ == "__main__":
    build()
