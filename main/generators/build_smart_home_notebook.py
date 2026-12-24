#!/usr/bin/env python3
"""生成《智能家居实验（Smart Home Lab）》Jupyter notebook（第五章，默认在线版 + offline/ 离线模拟版）。

先改这个脚本，再重新生成并执行 notebook；不要直接改 .ipynb。
离线模拟版回放的示例响应在 05_智能家居实验/smart_home_demo/archived_answers.json。
"""
import argparse
from pathlib import Path

import nbformat as nbf


def build_notebook(variant="online"):
    if variant not in {"online", "offline"}:
        raise ValueError(f"variant 只能是 online 或 offline：{variant!r}")
    is_offline = variant == "offline"
    nb = nbf.v4.new_notebook()
    cells = []
    md = lambda s: cells.append(nbf.v4.new_markdown_cell(s))
    code = lambda s: cells.append(nbf.v4.new_code_cell(s))

    # ============================================================ 封面
    if is_offline:
        md("""# 05 · 智能家居实验（Smart Home Lab · 离线模拟版）

> **离线模拟版**：本文件直接回放 `archived_answers.json` 中归档的四条真实响应，无需配置 `TYPESAFE_API_KEY` 即可完整演示投机提示与代码剪枝流程。需要调用真实 API 时，请打开默认在线版 [`../../05_智能家居实验/01_智能家居实验.ipynb`](../../05_智能家居实验/01_智能家居实验.ipynb)。

对应官方示例 [Smart Home Demo](https://docs.typesafe.ai/demos/smart-home) 的可运行复刻：3D 仿真屋 + 语音/文字指令 + 真实 Jev 投机提示管线。

**配套内容在文件夹 [`../../05_智能家居实验/smart_home_demo/`](../../05_智能家居实验/smart_home_demo/)**：
- `serve_smart_home.py` —— 本地服务（静态页 + Jev/ASR/chat 代理，密钥只走环境变量）
- `smart_home_playground.html` —— 单文件 3D 应用（Three.js + 追踪面板 + 成本统计）
- `question_pack.py` —— 问题包与房间状态，Notebook 和归档脚本共用
- `archived_answers.json` —— 离线回放使用的归档响应（由 `archive_answers.py` 生成）

> 上游仓库：[Bald0Wang/jev-playground → smart-home](https://github.com/Bald0Wang/jev-playground/tree/main/smart-home)（含实验报告 README 与演练场笔记本）。""")
    else:
        md("""# 05 · 智能家居实验（Smart Home Lab）

对应官方示例 [Smart Home Demo](https://docs.typesafe.ai/demos/smart-home) 的可运行复刻：3D 仿真屋 + 语音/文字指令 + 真实 Jev 投机提示管线。

> **默认在线版**：启动前需配置环境变量 `TYPESAFE_API_KEY`。如暂时没有密钥或网络受限，请直接使用专门的离线模拟版（无需密钥、直接回放归档响应）：[`../offline/05_智能家居实验/01_智能家居实验.ipynb`](../offline/05_智能家居实验/01_智能家居实验.ipynb)。

**配套内容在文件夹 [`smart_home_demo/`](smart_home_demo/)**：
- `serve_smart_home.py` —— 本地服务（静态页 + Jev/ASR/chat 代理，密钥只走环境变量）
- `smart_home_playground.html` —— 单文件 3D 应用（Three.js + 追踪面板 + 成本统计）
- `question_pack.py` —— 问题包与房间状态，Notebook 和归档脚本共用

> 上游仓库：[Bald0Wang/jev-playground → smart-home](https://github.com/Bald0Wang/jev-playground/tree/main/smart-home)（含实验报告 README 与演练场笔记本）。""")

    # ============================================================ 1
    md("""## 1. 官方 Demo 的三个模式

1. **投机提示（Speculative Prompting）**：一次 `/v1/systemone` 调用捆绑全部问题——意图、是否复合、范围、房间、设备类别，**外加五类设备的动作预判**（灯/风扇/音响/家电/门锁，哪怕与本指令无关也问）。代码识别主目标后在代码端剪枝无关分支，零二次往返。
2. **复合拆分**：noul 判定复合（如"关厨房灯然后锁书房门"）→ 交给小模型拆原子指令 → 每条并行再走一次 Jev。
3. **路由守卫**：常识问题（"1989 世界大赛冠军"）由 Jev 快速识别为信息请求，转交通用大模型回答——快而确定的走 Jev，开放式的走 LLM。

我们的复刻在此之上加了**串/并行工作流编排**（noul 判"谁必须先于谁"）与传统 LLM（step-5-preview）同题对照、成本/token 实时统计。""")

    # ============================================================ 2
    if is_offline:
        md("""## 2. 定位配套目录（离线模拟版）

本文件为离线模拟版，不要求配置 `TYPESAFE_API_KEY`，直接定位 `05_智能家居实验/smart_home_demo/` 下的问题包与归档响应（`archived_answers.json`）。""")
        code('''import json
from pathlib import Path

def demo_dir():
    """从当前目录逐级向上找 smart_home_demo/，从仓库的哪一层启动 Notebook 都能定位。"""
    for base in [Path.cwd(), *Path.cwd().parents]:
        for candidate in (
            base / "smart_home_demo",
            base / "05_智能家居实验" / "smart_home_demo",
            base / "main" / "05_智能家居实验" / "smart_home_demo",
        ):
            if (candidate / "serve_smart_home.py").is_file():
                return candidate
    raise FileNotFoundError("没有找到 smart_home_demo/，请把工作目录切到仓库里再运行")

DEMO_DIR = demo_dir()
RUN_MODE = "offline"
print("配套目录：", DEMO_DIR.name)
print("运行方式：离线模拟（回放 archived_answers.json，无需 TYPESAFE_API_KEY）")''')
    else:
        md("""## 2. 启动配套应用

本格在 8843 端口启动一个独立的服务实例（默认端口是 8810，换端口是为了不和你已经打开的页面冲突），然后读取 `/api/health` 确认服务进程已拿到 `TYPESAFE_API_KEY`。

没有配置 `TYPESAFE_API_KEY` 时会提示改用离线模拟版 [`../offline/05_智能家居实验/01_智能家居实验.ipynb`](../offline/05_智能家居实验/01_智能家居实验.ipynb)。语音与大模型对照另需 `STEPFUN_API_KEY`，本 Notebook 不使用。

本格启动的服务进程由本 Notebook 保管：句柄留在 `SERVER` 里，标准输出写进一个诊断日志文件，内核关闭时一并结束。""")

        code('''import atexit, json, os, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path

PORT = 8843
BASE = f"http://127.0.0.1:{PORT}"

def get(path, timeout=2):
    """GET 本地服务；连不上或端口被别的程序占用时返回 None。"""
    try:
        with urllib.request.urlopen(f"{BASE}{path}", timeout=timeout) as response:
            return json.loads(response.read())
    except (OSError, ValueError):
        return None

def demo_dir():
    """从当前目录逐级向上找 smart_home_demo/，从仓库的哪一层启动 Notebook 都能定位。"""
    for base in [Path.cwd(), *Path.cwd().parents]:
        for candidate in (
            base / "smart_home_demo",
            base / "05_智能家居实验" / "smart_home_demo",
            base / "main" / "05_智能家居实验" / "smart_home_demo",
        ):
            if (candidate / "serve_smart_home.py").is_file():
                return candidate
    raise FileNotFoundError("没有找到 smart_home_demo/，请把工作目录切到仓库里再运行")

SERVER = globals().get("SERVER")          # 本 Notebook 自己启动的服务进程；重跑时不丢失旧句柄
server_log = globals().get("server_log")

def start_server():
    global SERVER, server_log
    if SERVER is not None and SERVER.poll() is None:
        SERVER.terminate()
        try:
            SERVER.wait(timeout=5)
        except subprocess.TimeoutExpired:
            SERVER.kill()
    handle, server_log = tempfile.mkstemp(prefix="smart_home_server_", suffix=".log")
    with os.fdopen(handle, "w", encoding="utf-8") as log:   # 子进程继承句柄后，这里关掉自己的一份
        SERVER = subprocess.Popen([sys.executable, "-u", "serve_smart_home.py", "--port", str(PORT), "--no-open"],
                                  cwd=str(demo_dir()), stdout=log, stderr=subprocess.STDOUT)

    @atexit.register
    def stop_server():   # 内核关闭时结束自己启动的进程；不是自己启动的服务不去动
        if SERVER is not None and SERVER.poll() is None:
            SERVER.terminate()
            try:
                SERVER.wait(timeout=5)
            except subprocess.TimeoutExpired:
                SERVER.kill()

    for _ in range(60):
        health = get("/api/health")
        if health is not None or SERVER.poll() is not None:
            break
        time.sleep(0.25)
    return health

health = get("/api/health")
OWNED = False
if health is None:
    health = start_server()
    OWNED = health is not None
if health is None or "jev" not in health:
    tail = Path(server_log).read_text(encoding="utf-8", errors="replace")[-600:] if server_log else ""
    raise RuntimeError(f"{BASE} 上没有可用的演示服务。诊断日志：{server_log}\\n{tail}")
if not health["jev"]:
    raise RuntimeError(
        "当前服务进程未配置 TYPESAFE_API_KEY。请设置密钥后重启服务；"
        "如暂无密钥，请改用离线模拟版：main/offline/05_智能家居实验/01_智能家居实验.ipynb"
    )

DEMO_DIR = demo_dir()
HEALTH = health
RUN_MODE = "live"
print("能力：", json.dumps(health, ensure_ascii=False))
print(f"服务：{'本 Notebook 启动' if OWNED else '启动前已在运行（不是本 Notebook 启动的，结束时不会关闭它）'}")
print("运行方式：实时（真实调用 Jev）")''')

    # ============================================================ 3
    md("""## 3. 在 Notebook 里复刻一次投机调用

不看页面也能体验核心机制：把官方式样的**问题包**（意图 + 复合判断 + 设备类别 + 三类动作预判）一次发给 Jev，观察返回的完整概率分布——包括与本指令无关的"投机"答案。问题包的全文在 `smart_home_demo/question_pack.py`。

模型只回答问题，**采纳哪一个是代码决定的**，规则与页面里的管线一致：

1. 先看 `intent`：不是设备控制指令（状态查询、常识问题）就不采纳任何动作；
2. 再看 `is_compound`：复合指令先拆成原子指令，再逐条处理；
3. 最后按 `category` 只选**一个**配套的动作问题，例如 `lighting → light_action`、`appliance → appliance_action`；
4. 其余动作答案是投机得到的，代码端直接丢弃。类别不明、或该类别没有配套动作问题时，不默认采纳。

下面用四条指令各走一遍：家电、开灯、状态查询、复合指令。""")

    ask_body = '''def ask(utterance):
    """离线模拟：从 archived_answers.json 回放归档响应，不发起网络请求。"""
    archive = json.loads((DEMO_DIR / "archived_answers.json").read_text(encoding="utf-8"))
    answers = archive["answers"].get(utterance)
    if answers is None:
        return None, "离线模拟版没有这条指令的归档响应；如需测试自定义指令，请配置 TYPESAFE_API_KEY 运行默认在线版"
    return answers, f"离线示例 · {archive['source']}"''' if is_offline else '''def ask(utterance):
    """向本地服务 /api/jev 发起真实请求，返回 (answers, 来源说明)。"""
    request = urllib.request.Request(
        f"{BASE}/api/jev", data=json.dumps(pack.payload_for(utterance), ensure_ascii=False).encode(),
        headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            wire = json.loads(response.read())
    except urllib.error.HTTPError as error:
        detail = json.loads(error.read() or b"{}")
        return None, f"本地服务返回 HTTP {error.code}：{detail.get('error', '')}"
    except OSError as error:
        return None, f"连不上本地服务：{error}"
    if not wire.get("ok"):
        return None, f"上游返回失败：status={wire.get('status')} {str(wire.get('body'))[:160]}"
    return wire["body"]["answers"], f"真实调用 · {wire['body'].get('model', 'jev-latest')} · 上游耗时 {wire['upstream_ms']} ms"'''

    code(f'''import importlib, sys, urllib.error

sys.path.insert(0, str(DEMO_DIR))
import question_pack as pack
importlib.reload(pack)   # 重复运行本格时读到最新的问题包

QUESTIONS, UTTERANCES = pack.QUESTIONS, pack.UTTERANCES
ACTIONS = pack.ACTION_QUESTIONS
print("问题：", "、".join(QUESTIONS))

{ask_body}

def decide(answers):
    """代码端的分支选择。返回 (要执行的动作, 每个看过的问题的处置)。"""
    used = {{}}
    intent = answers["intent"]["choice"]
    if intent != "smart_home_command":
        used["intent"] = f"意图是 {{intent}}：不采纳任何动作"
        return {{}}, used
    used["intent"] = "设备控制指令"
    if answers["is_compound"]["noul"] >= 0.5:
        used["is_compound"] = "复合指令：先拆成原子指令再逐条处理，本格不执行"
        return {{}}, used
    used["is_compound"] = "单一指令"
    category = answers["category"]["choice"]
    question = {{"lighting": "light_action", "appliance": "appliance_action", "lock": "lock_action"}}.get(category)
    used["category"] = (f"类别 {{category}} → 只看 {{question}}" if question
                        else f"类别 {{category}} 没有配套的动作问题：不采纳")
    if question is None:
        return {{}}, used
    used[question] = f"采纳 {{question}} = {{answers[question]['choice']}}"
    return {{question: answers[question]["choice"]}}, used

def distribution(answer):
    """完整分布，按概率从高到低；Noul 只返回一个数。"""
    if "noul" in answer:
        return f"是 {{answer['noul']:.2f}} · 否 {{1 - answer['noul']:.2f}}"
    ranked = sorted(answer["probabilities"].items(), key=lambda item: -item[1])
    return " · ".join(f"{{label}} {{prob:.2f}}" for label, prob in ranked)

def run_once(utterance):
    answers, source = ask(utterance)
    print(f"指令：{{utterance}}    [{{source}}]")
    if answers is None:
        print(f"  没有拿到答案：{{source}}\\n")
        return
    actions, used = decide(answers)
    for name, answer in answers.items():
        if "noul" in answer:
            value = f"{{'是' if answer['noul'] >= 0.5 else '否'}}（{{answer['noul']:.2f}} 判为“是”）"
        else:
            value = f"{{answer['choice']}} ({{max(answer['probabilities'].values()):.2f}})"
        extra = f"   [{{distribution(answer)}}]" if name in ACTIONS else ""
        note = used.get(name) or "剪枝：本次用不到的投机答案"
        print(f"  {{name:17s}}= {{value}}{{extra}}\\n  {{'':17s}}← {{note}}")
    print(f"  决定：{{actions if actions else '不执行动作'}}\\n")

for utterance in UTTERANCES:
    run_once(utterance)''')

    md("""**观察与理解**

- **“把咖啡烧上”**：类别是家电，代码只采纳 `appliance_action`。`light_action`、`lock_action` 也返回了完整分布（大概率是"保持现状"），这就是投机提示：问都问了，真用到灯或门锁的指令时不用再跑一趟；本次用不到的，代码端直接丢弃。
- **“打开客厅灯”**：类别是灯，采纳的是 `light_action`。注意 `appliance_action` 同样答了 `turn_on`——如果按固定名称采纳，就会顺手"打开"咖啡机。模型对每个投机问题都给出最合理的猜测，这个猜测对本条指令是否有意义，要由代码判断。
- **“客厅灯开着吗”**：意图是状态查询，三个动作答案全部丢弃。答案来自本地状态，不需要模型给出。
- **“关厨房灯，然后锁书房门”**：`is_compound` 判为复合，先拆分再逐条处理。此时 `category` 只描述了其中一个目标，按它选一个动作会漏掉另一半。

固定名称的“采纳”标记之所以危险，正体现在后三条：它会把每条指令都当成同一种分支。""")

    if not is_offline:
        # ============================================================ 4
        md("""## 4. 打开 3D 应用体验

内嵌窗口可直接操作（拖拽旋转 3D、点设备、切管线、双路对比）；麦克风建议在独立标签页体验（部分浏览器限制 iframe 内录音）。

页面的样式与 3D 脚本来自外部 CDN，加载失败时页面顶部会列出缺了哪一项；那种情况下页面上的输入面板不会启动，第 3 节的文字调用不受影响。""")

        code('''from IPython.display import HTML
HTML(f"""
<div style="border:1px solid #334155;border-radius:12px;overflow:hidden">
  <iframe src="{BASE}/" style="width:100%;height:880px;border:0" allow="microphone"></iframe>
</div>
<p style="font-size:12px;color:#64748b">独立标签页：<a href="{BASE}/" target="_blank">{BASE}/</a>
· 语音需 STEPFUN_API_KEY</p>""")''')

        # ============================================================ 5
        md("""## 5. 收尾

本 Notebook 启动的服务进程（第 2 节的 `SERVER`）会在内核关闭或重启时结束；也可以运行下面的格子立刻结束它。如果第 2 节显示服务是"启动前已在运行"，它不是这里启动的，这里不会去动它。

直接「全部运行」时，这一格会在你打开页面之前就结束服务。要体验 3D 页面，先跳过这一格，看完再运行。""")

        code('''if SERVER is not None:
    if SERVER.poll() is None:
        SERVER.terminate()
        try:
            SERVER.wait(timeout=5)
        except subprocess.TimeoutExpired:
            SERVER.kill()
            SERVER.wait()
    print(f"已结束本 Notebook 启动的服务；诊断日志 {Path(server_log).name} 留在系统临时目录，"
          "路径可用 tempfile.gettempdir() 查看")
else:
    stop = f"taskkill /PID {HEALTH['pid']} /F" if os.name == "nt" else f"kill {HEALTH['pid']}"
    print(f"{BASE} 上的服务（PID {HEALTH['pid']}）不是本 Notebook 启动的，保持运行；"
          f"确实要结束它时，在终端运行：{stop}")''')

    nb["cells"] = cells
    nb.metadata["kernelspec"] = {"display_name": "Python 3", "language": "python", "name": "python3"}
    nb.metadata["jev_cookbook"] = {"chapter": "smart_home", "variant": variant,
                                   "generator": "generators/build_smart_home_notebook.py"}
    return nb


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant", choices=["online", "offline", "both"], default="both")
    args = parser.parse_args(argv)
    main_dir = Path(__file__).resolve().parent.parent
    variants = ["online", "offline"] if args.variant == "both" else [args.variant]
    for variant in variants:
        nb = build_notebook(variant=variant)
        nbf.validate(nb)
        output = (main_dir / "offline/05_智能家居实验/01_智能家居实验.ipynb" if variant == "offline"
                  else main_dir / "05_智能家居实验/01_智能家居实验.ipynb")
        output.parent.mkdir(parents=True, exist_ok=True)
        with open(output, "w", encoding="utf-8", newline="\n") as handle:
            nbf.write(nb, handle)
        print(f"✅ [{variant}] 已生成 {output.name}，共 {len(nb.cells)} 个单元格")


if __name__ == "__main__":
    main()
