"""共用生成器组件；生成后的每本 Notebook 均包含完整代码，可独立运行。"""
from __future__ import annotations

import hashlib
import json
import math
import textwrap
from pathlib import Path

import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]
OFFICIAL = "https://docs.typesafe.ai/"
CHINESE = "https://datawhalechina.github.io/jev-cookbook/"

# 章节文件名：编号与官方文档（docs.typesafe.ai/llms.txt）导航顺序一致；
# 官方文档中没有对应章节的笔记本不编号（如 Pi_Jev、DSH_Jev）。
FILENAMES = {  # 五章文件夹结构：值含相对路径（不含 .ipynb）
    "introduction": "01_认识Jev/01_认识Jev",
    "system_one": "02_核心概念/01_SystemOne",
    "state": "02_核心概念/02_状态",
    "primitives": "02_核心概念/03_原语",
    "confidence": "02_核心概念/04_置信度",
    "build_with_typesafe": "02_核心概念/05_应用构建",
    "patterns": "03_架构模式/01_架构模式",
}
PENDING_STATUS = "**验证状态：真实 API 待验收。** 本文件尚未执行真实 API；离线检查仅验证代码路径。"
FOUNDATIONS_LIVE_STATUS = "**验证状态：已执行真实 API。** 模型、日期、调用次数和分支缺口见文末的执行记录；结论仍需人工核对。"
COOKBOOK_LIVE_STATUS = "**验证状态：已执行真实 API。** 模型、日期和调用次数见文末的执行记录；结论仍需人工核对。"


def pinned_sdk():
    """从约束文件读取 SDK 版本，让 Notebook 里的安装命令、封面和环境约束保持一致。"""
    constraints = Path(__file__).resolve().parent / "constraints-foundations.txt"
    for line in constraints.read_text(encoding="utf-8").splitlines():
        if line.startswith("typesafe-sdk=="):
            return line.split("==", 1)[1].strip()
    raise ValueError("constraints-foundations.txt 里没有 typesafe-sdk 的固定版本")


SDK_PIN = pinned_sdk()


def sources(path):
    return f"[官方原文]({OFFICIAL}{path}) · [中文参考]({CHINESE}{path}/)"


# 仓库里其余的 Notebook（不在上面的七章里），只需要在正文中链接过去。
OTHER_NOTEBOOKS = {
    "images": "02_核心概念/06_图像输入",
    "box": "02_核心概念/07_box定位",
}


def notebook_link(slug, text=None, variant="online"):
    """指向本仓库另一本 Notebook 的相对链接；七章都放在一级章节目录下，所以统一是 ../ 开头。"""
    target = FILENAMES.get(slug) or OTHER_NOTEBOOKS[slug]
    return f"[{text or target}](../{target}.ipynb)"


OFFLINE_ROOT = ROOT / "offline"
OFFLINE_BANNER = "> **离线模拟版**：本文件使用内置示例答案模拟代码与分支路径，无需配置 `TYPESAFE_API_KEY`；示例数据不是真实模型预测或校准证据。需要调用真实 API 时，请打开默认在线版。\n\n"


class Chapter:
    def __init__(self, slug, title, path, objective, outline, calls=None, variant="online"):
        if variant not in {"online", "offline"}:
            raise ValueError(f"variant 只能是 online 或 offline，收到：{variant!r}")
        self.slug = slug
        self.path = path
        self.variant = variant
        self.is_offline = variant == "offline"
        self.nb = nbf.from_dict(json.loads((Path(__file__).resolve().parent / "templates/tutorial.ipynb").read_text()))
        self.nb.cells = []
        calls_text = f"（实验部分约 {calls} 次真实请求，另有 1 次连通性检查）" if calls else ""
        rel_path = f"{FILENAMES[slug]}.ipynb"
        if self.is_offline:
            prep_row = "| 0. 准备 | 安装库、离线替身、调用助手与本章离线示例 |"
            run_block = f"""## 运行要求（离线模拟版）

- Python ≥ 3.10；本章使用 `typesafe-sdk=={SDK_PIN}`。
- **无需 `TYPESAFE_API_KEY`**，也不联网；直接从头到尾运行即可模拟全部代码分支。
- 离线示例按本章内置输入预先构造，用于无密钥或网络受限时跑通流程，**不作为真实模型准确率或校准依据**。
- 需要运行默认在线版（调用真实 API），请打开 [`../../{rel_path}`](../../{rel_path})。

在本仓库 `main/` 目录创建环境并打开本文件：

```bash
./setup_env.sh
.venv/bin/python -m pip install -r requirements.txt -c generators/constraints-foundations.txt
.venv/bin/jupyter lab offline/{rel_path}
```

Windows 把 `.venv/bin/` 换成 `.venv\\Scripts\\`。

产品名、字段名和选项 key 保持英文，state、提示词与解说使用中文。
批量执行与验收记录见 [MAINTENANCE.md](../../MAINTENANCE.md)。"""
            header = f"# {title}（离线模拟版）\n\n{OFFLINE_BANNER}"
        else:
            prep_row = "| 0. 准备 | 安装库、配置客户端、连通性测试与调用助手 |"
            run_block = f"""## 运行要求（默认在线版）

- Python ≥ 3.10；本章使用 `typesafe-sdk=={SDK_PIN}`。
- 需要启动进程的 `TYPESAFE_API_KEY` 环境变量，密钥不要写进 Notebook。
- **暂时没有密钥或网络受限？** 请直接使用专门的离线模拟版（无需密钥、可跑通全部分支）：[`../offline/{rel_path}`](../offline/{rel_path})。

在本仓库 `main/` 目录创建环境并打开本文件：

```bash
./setup_env.sh
.venv/bin/python -m pip install -r requirements.txt -c generators/constraints-foundations.txt
export TYPESAFE_API_KEY=你的key
.venv/bin/jupyter lab {rel_path}
```

Windows 把 `.venv/bin/` 换成 `.venv\\Scripts\\`。

产品名、字段名和选项 key 保持英文，state、提示词与解说使用中文。

{PENDING_STATUS}
批量执行与验收记录见 [MAINTENANCE.md](../MAINTENANCE.md)。"""
            header = f"# {title}\n\n"
        self.md(f"""{header}针对官方文档对应章节的可运行实验笔记，全部实验使用**中文场景与中文提示词**。
面向会基础 Python、刚接触 AI Agent 的读者。

**学习目标：** {objective}

{sources(path)}。本章以中文重述理论、复刻对应场景；扩展实验会单独说明。
所有客户、订单及消息均为教学合成数据。

## 笔记本结构

| 章节 | 内容 |
|---|---|
{prep_row}
{outline}
| 练习与小结 | 练习、自查、总结；附录是本次执行记录 |

实验按**原理 → 理论根基 → 定义数据 → 定义问题 → 调用 → 解读结果**展开，每个代码单元格只做一件事，
可以直接顺着跑完{calls_text}。

{run_block}
""")

    def md(self, text):
        self.nb.cells.append(nbf.v4.new_markdown_cell(textwrap.dedent(text).strip()))

    def code(self, text, tags=None):
        source = textwrap.dedent(text).strip()
        if len(source.splitlines()) > 30:
            raise ValueError(f"{self.slug}: 代码格超过 30 行：{source[:90]}")
        self.nb.cells.append(nbf.v4.new_code_cell(source, metadata={"tags": tags or []}))

    def step(self, explanation, source, observation=None, tags=None):
        self.md(explanation)
        self.code(source, tags=tags)
        if observation:
            self.md(f"**观察与理解：** {observation}")

    def offline_md(self, text):
        if self.is_offline:
            self.md(text)

    def offline_code(self, text, tags=None):
        if self.is_offline:
            self.code(text, tags=tags)

    def offline_step(self, explanation, source, observation=None, tags=None):
        if self.is_offline:
            self.step(explanation, source, observation=observation, tags=tags)

    def mode_code(self, online_source, offline_source, tags=None):
        self.code(offline_source if self.is_offline else online_source, tags=tags)

    def mode_step(self, explanation, online_source, offline_source, observation=None, tags=None):
        self.step(explanation, offline_source if self.is_offline else online_source,
                  observation=observation, tags=tags)

    def prepare(self):
        if self.is_offline:
            self._prepare_offline()
        else:
            self._prepare_online()

    def _prepare_online(self):
        rel_path = f"{FILENAMES[self.slug]}.ipynb"
        self.md("## 0. 准备\n\n本节完成依赖检查、客户端配置、连通性测试与结果打印辅助函数；独立运行时不要跳过。")
        self.step("### 0.1 安装依赖\n\n推荐先运行 `setup_env.sh`。只有当前内核缺少 SDK 时，本格才安装依赖，版本与环境约束文件一致。",
                  f'''import importlib.util
if importlib.util.find_spec("typesafe_sdk") is None:
    %pip install -q typesafe-sdk=={SDK_PIN}''',
                  "安装时的包名是 `typesafe-sdk`，Python 里导入名是 `typesafe_sdk`。")
        self.step("### 0.2 导入与配置\n\n默认模型用官方的稳定别名，便于跟随当前版本；需要复现时改成带版本的 ID，例如 `jev-1.14.0`。不要把密钥写进 Notebook。",
                  f'''import os
import json
import time
import math
from datetime import datetime, timezone
from importlib.metadata import version
from typesafe_sdk import (
    Choice, Score, Noul, NoulCriteria, TypeSafeClient, RetryPolicy,
)

MODEL = os.environ.get("TYPESAFE_DEFAULT_MODEL", "jev-latest")
API_KEY = os.environ.get("TYPESAFE_API_KEY", "")
if not API_KEY:
    raise RuntimeError(
        "未配置 TYPESAFE_API_KEY。请先在环境变量中设置密钥；"
        "如暂无密钥或网络受限，请改用离线模拟版：main/offline/{rel_path}"
    )
client = TypeSafeClient(
    api_key=API_KEY, model=MODEL, timeout=30, retry=RetryPolicy(max_retries=0))
print("模式：live ｜SDK：", version("typesafe-sdk"), "｜模型配置：", MODEL)''')
        self.step("### 0.3 连通性测试\n\n用一条 Noul 检查真实响应能否返回，并记下服务端实际使用的模型版本。鉴权、网络、限流与输入错误直接抛出。",
                  '''ping = client.system_one("你好", {"greeting": Noul(
    instructions="这段文字是否在打招呼？")})
PING = {"source": "live", "model": ping.model,
        "input_tokens": ping.usage.input_tokens,
        "output_tokens": ping.usage.output_tokens}
print(json.dumps(PING, ensure_ascii=False))''',
                  "看到 `source=live` 说明密钥和网络已打通，后面的实验会使用真实模型返回。")
        self.step("### 0.4 统一调用入口\n\n封装 `ts.call(state, questions, label)`：发请求、校验响应结构、记录模型版本与 token 用量，供文末执行记录汇总。",
                  '''CALL_LOG = []


def record_call(label, response, start):
    CALL_LOG.append({"case": label, "source": "live", "model": response.model,
                     "seconds": time.perf_counter() - start,
                     "input_tokens": response.usage.input_tokens,
                     "output_tokens": response.usage.output_tokens})


class TS:
    def call(self, state, questions, label=None):
        label = label or "+".join(questions)
        start = time.perf_counter()
        response = client.system_one(state, questions)
        validate_response(response, questions)
        record_call(label, response, start)
        return response


ts = TS()''')
        self.step("校验结构与数值契约；只断言接口应满足的性质，不断言真实模型必须预测某个标签。",
                  '''def validate_response(response, questions):
    if set(response.answers) != set(questions):
        raise ValueError("答案 ID 与问题 ID 不一致")
    for key, question in questions.items():
        answer = response.answers[key]
        if isinstance(question, Noul):
            if not 0 <= answer.noul <= 1:
                raise ValueError("Noul 超出概率范围")
            continue
        probabilities = answer.probabilities
        if not all(math.isfinite(p) and 0 <= p <= 1 for p in probabilities.values()):
            raise ValueError("概率值无效")
        if not math.isclose(sum(probabilities.values()), 1, abs_tol=0.02):
            raise ValueError("概率之和偏离 1")
        if not 0 <= answer.confidence <= 1:
            raise ValueError("confidence 超出范围")
        if isinstance(question, Choice):
            if set(probabilities) != set(question.criteria):
                raise ValueError("Choice 选项集合不一致")
            if answer.choice not in probabilities:
                raise ValueError("Choice 标签不在选项中")
        else:
            levels = set(range(len(question.criteria)))
            if set(probabilities) != levels or set(answer.legend) != levels:
                raise ValueError("Score 的级别集合不一致")
            expected = sum(int(k) * p for k, p in probabilities.items())
            if not math.isclose(answer.score, expected, abs_tol=0.03):
                raise ValueError("Score 与概率加权期望不一致")''',
                  "容差用于兼容服务端的浮点舍入；这一步确保响应结构合法，方便下游代码安全读取。")
        self.step("显示结果时统一列出类型、概率和置信度；Noul 不额外制造 confidence 字段。浮点数只保留四位小数。",
                  '''def rounded(value, digits=4):
    if isinstance(value, float):
        return round(value, digits)
    if isinstance(value, dict):
        return {key: rounded(item, digits) for key, item in value.items()}
    return value


def show(response):
    rows = {}
    for key, answer in response.answers.items():
        rows[key] = {name: rounded(getattr(answer, name)) for name in
                     ("type", "choice", "score", "noul", "confidence", "probabilities", "legend")
                     if hasattr(answer, name)}
    print(json.dumps(rows, ensure_ascii=False, indent=2))''')

    def _prepare_offline(self):
        self.md("## 0. 准备（离线模拟）\n\n本节定义离线替身与示例查表工具，无需配置密钥即可运行后续全部实验与分支。")
        self.step("### 0.1 安装依赖\n\n推荐先运行 `setup_env.sh`。只有当前内核缺少 SDK 时，本格才安装依赖，版本与环境约束文件一致。",
                  f'''import importlib.util
if importlib.util.find_spec("typesafe_sdk") is None:
    %pip install -q typesafe-sdk=={SDK_PIN}''',
                  "安装时的包名是 `typesafe-sdk`，Python 里导入名是 `typesafe_sdk`。")
        self.step("### 0.2 导入与配置\n\n离线模拟版默认 `RUN_MODE = \"offline\"`，不发起任何网络请求，也不需要 `TYPESAFE_API_KEY`。",
                  '''import os
import json
import time
import math
from datetime import datetime, timezone
from importlib.metadata import version
from typesafe_sdk import Choice, Score, Noul, NoulCriteria

MODEL = os.environ.get("TYPESAFE_DEFAULT_MODEL", "jev-latest")
RUN_MODE = "offline"
client = None
PING = {"source": "offline", "reason": "离线模拟版：不发起网络请求"}
print("模式：", RUN_MODE, "｜离线替身（无需密钥）｜SDK：", version("typesafe-sdk"))''')
        self.step("### 0.4 离线替身\n\n下面的 `_FakeAnswer` 和 `_FakeResponse` 与官方 SDK 响应对象的属性完全一致，用来在无密钥时跑通代码分支，后面的实验代码不需要区分在线还是离线。",
                  '''class _FakeAnswer:
    def __init__(self, type_, **values):
        self.type = type_
        for name, value in values.items():
            setattr(self, name, value)


class _FakeResponse:
    def __init__(self, answers):
        self.answers = answers
        self.choices = {k: v for k, v in answers.items() if v.type == "choice"}
        self.scores = {k: v for k, v in answers.items() if v.type == "score"}
        self.nouls = {k: v for k, v in answers.items() if v.type == "noul"}
        self.model = "人工示例，非模型预测"
        self.usage = _FakeAnswer("usage", input_tokens=0, output_tokens=0)''')
        self.step("Choice 和 Score 的置信度各有一个公式，来自官方[置信度](https://docs.typesafe.ai/confidence)页。",
                  '''def choice_confidence(probabilities):
    """Choice：最大概率高出“均分”多少。只有最大概率起作用。"""
    n = len(probabilities)
    return (max(probabilities.values()) - 1 / n) / (1 - 1 / n)


def score_confidence(probabilities):
    """Score：概率加权的“离最可能级别有多远”，再和均匀分布时的同一距离相比。"""
    levels = sorted(probabilities)
    peak = max(levels, key=probabilities.get)
    spread = sum(p * abs(level - peak) for level, p in probabilities.items())
    even = sum(abs(level - (len(levels) - 1) / 2) for level in levels) / len(levels)
    return max(0.0, 1 - spread / even)''',
                  "两个公式不一样：Choice 只看最大概率，Score 还看概率离峰值有多远，所以 Choice 的公式不能套在 Score 上。")
        self.step("构造示例答案。分数取分布的期望，置信度用上面的公式从分布算出来，不另外指定。",
                  '''def fake_noul(probability):
    return _FakeAnswer("noul", noul=probability)


def fake_choice(probabilities):
    return _FakeAnswer("choice", choice=max(probabilities, key=probabilities.get),
                       probabilities=dict(probabilities),
                       confidence=round(choice_confidence(probabilities), 4))


def fake_score(probabilities, legend):
    """probabilities：{级别编号: 概率}，没写到的级别记 0；legend：按级别顺序排列的描述。"""
    full = {level: probabilities.get(level, 0.0) for level in range(len(legend))}
    if not math.isclose(sum(full.values()), 1, abs_tol=1e-6):
        raise ValueError(f"示例分布的概率之和不是 1：{probabilities}")
    return _FakeAnswer("score", score=round(sum(level * p for level, p in full.items()), 4),
                       probabilities=full, legend=dict(enumerate(legend)),
                       confidence=round(score_confidence(full), 4))''',
                  "例如概率 {0: 0.05, 1: 0.26, 2: 0.69} 对应分数 1.64。Score 的置信度：离最可能级别（2）的概率加权距离是 0.05 × 2 + 0.26 × 1 = 0.36，均匀分布时这个距离是 2/3，所以置信度 = 1 − 0.36 ÷ (2/3) = 0.46。不能把另一个数与该分布配在一起。")
        self.step("### 0.5 统一调用入口\n\n每次调用记录来源、模型与 token 用量。离线耗时记为 None，不把本地字典访问当成模型速度。",
                  '''CALL_LOG = []


def record_call(label, source, response, start):
    CALL_LOG.append({"case": label, "source": source, "model": response.model,
                     "seconds": time.perf_counter() - start if source == "live" else None,
                     "input_tokens": response.usage.input_tokens,
                     "output_tokens": response.usage.output_tokens})
    if source == "offline":
        print("离线替身（未调用真实模型）：", label, "；人工答案，仅演示代码路径")''',
                  "没有密钥时 seconds 为 None，token 为 0：它们表示“没有测量”，不是“很快、很便宜”。")
        self.code('''class TS:
    def call(self, state, questions, offline_answers, label=None):
        label = label or "+".join(questions)
        start = time.perf_counter()
        response = _FakeResponse(offline_answers)
        validate_response(response, questions)
        record_call(label, "offline", response, start)
        return response


ts = TS()''')
        self.md("离线模拟版的 `TS` 直接返回本章内置的示例响应，并做同样的结构校验与调用记录，方便无密钥时完整跑通所有代码分支。")
        self.step("校验结构与数值契约；只断言接口应满足的性质，不断言真实模型必须预测某个标签。",
                  '''def validate_response(response, questions):
    if set(response.answers) != set(questions):
        raise ValueError("答案 ID 与问题 ID 不一致")
    for key, question in questions.items():
        answer = response.answers[key]
        if isinstance(question, Noul):
            if not 0 <= answer.noul <= 1:
                raise ValueError("Noul 超出概率范围")
            continue
        probabilities = answer.probabilities
        if not all(math.isfinite(p) and 0 <= p <= 1 for p in probabilities.values()):
            raise ValueError("概率值无效")
        if not math.isclose(sum(probabilities.values()), 1, abs_tol=0.02):
            raise ValueError("概率之和偏离 1")
        if not 0 <= answer.confidence <= 1:
            raise ValueError("confidence 超出范围")
        if isinstance(question, Choice):
            if set(probabilities) != set(question.criteria):
                raise ValueError("Choice 选项集合不一致")
            if answer.choice not in probabilities:
                raise ValueError("Choice 标签不在选项中")
        else:
            levels = set(range(len(question.criteria)))
            if set(probabilities) != levels or set(answer.legend) != levels:
                raise ValueError("Score 的级别集合不一致")
            expected = sum(int(k) * p for k, p in probabilities.items())
            if not math.isclose(answer.score, expected, abs_tol=0.03):
                raise ValueError("Score 与概率加权期望不一致")''',
                  "容差用于兼容服务端的浮点舍入；这一步确保响应结构合法，方便下游代码安全读取。")
        self.step("显示结果时统一列出类型、概率和置信度；Noul 不额外制造 confidence 字段。浮点数只保留四位小数，免得输出里满是 0.7299999 这样的舍入尾巴。",
                  '''def rounded(value, digits=4):
    if isinstance(value, float):
        return round(value, digits)
    if isinstance(value, dict):
        return {key: rounded(item, digits) for key, item in value.items()}
    return value


def show(response):
    rows = {}
    for key, answer in response.answers.items():
        rows[key] = {name: rounded(getattr(answer, name)) for name in
                     ("type", "choice", "score", "noul", "confidence", "probabilities", "legend")
                     if hasattr(answer, name)}
    print(json.dumps(rows, ensure_ascii=False, indent=2))''')
        self.md("### 0.6 本章离线示例数据\n\n离线示例全部按本章内置输入预先构造，用来在没有密钥时走通分支（不能当作真实模型的准确率或校准依据）。如果你修改了输入内容，代码会直接提示找不到对应示例，不会借用别的答案。")
        self.code('''def state_key(state):
    """把输入变成可以查表的键：字符串原样用，对象和数组按固定的方式序列化。"""
    return state if isinstance(state, str) else json.dumps(state, ensure_ascii=False, sort_keys=True)


def sample_for(samples, key):
    """按输入取离线示例；取不到就说明输入改过了，不借用别的答案。"""
    if key not in samples:
        raise KeyError(f"离线示例里没有这段输入的答案（输入可能改过）：{str(key)[:60]!r}")
    return samples[key]''')

    def finish(self, recap, exercise, answer, readings=""):
        self.md(f"## 练习与自查\n\n{exercise}")
        self.md(f"<details><summary>参考思路：先完成练习再展开</summary>\n\n{answer}\n\n</details>")
        self.md(f"## 小结\n\n{recap}\n\n{readings}")
        if self.is_offline:
            self.step("## 附录：本次执行记录\n\n下面的 JSON 由本次离线模拟计算，仅用于确认代码与分支跑通。",
                      '''AUDIT = {
    "kind": "jev_execution_audit",
    "executed_at_utc": datetime.now(timezone.utc).isoformat(),
    "sdk": version("typesafe-sdk"), "requested_model": MODEL, "model": PING.get("model"),
    "mode": RUN_MODE, "ping": PING,
    "real_calls": sum(x["source"] == "live" for x in CALL_LOG),
    "offline_calls": sum(x["source"] == "offline" for x in CALL_LOG),
    "input_tokens": sum(x["input_tokens"] for x in CALL_LOG if x["source"] == "live"),
    "cases": CALL_LOG,
    "coverage": globals().get("COVERAGE", {}),
    "validation_status": "offline_only_not_model_evidence",
}
print(json.dumps(AUDIT, ensure_ascii=False, indent=2))''', tags=["execution-audit"])
        else:
            self.step("## 附录：本次执行记录\n\n先关闭连接，再生成记录。下面的 JSON 由实际运行计算，批量执行器据此检查来源；只需要摘要时看 `model`、`real_calls` 和 `input_tokens` 三个字段。",
                      '''client.close()''')
            self.md("查看真实输出时注意区分**开发调试样本**和**留出测试集**：用来反复调提示词、调阈值的例子，不能再拿来算最终准确率；输出里的耗时也是当前网络下的单次记录。")
            self.code('''AUDIT = {
    "kind": "jev_execution_audit",
    "executed_at_utc": datetime.now(timezone.utc).isoformat(),
    "sdk": version("typesafe-sdk"), "requested_model": MODEL, "model": PING.get("model"),
    "mode": "live", "ping": PING,
    "real_calls": len(CALL_LOG),
    "offline_calls": 0,
    "input_tokens": sum(x["input_tokens"] for x in CALL_LOG),
    "cases": CALL_LOG,
    "coverage": globals().get("COVERAGE", {}),
    "validation_status": "live_executed_requires_review" if (
        PING["source"] == "live" and CALL_LOG
    ) else "offline_only_not_model_evidence",
}
print(json.dumps(AUDIT, ensure_ascii=False, indent=2))''', tags=["execution-audit"])

    def save(self):
        # 合并相邻说明，保留完整叙事，并将单元格密度调整到约 3:2。
        code_count = sum(cell.cell_type == "code" for cell in self.nb.cells)
        target_md_count = math.ceil(code_count * 1.5)
        while sum(cell.cell_type == "markdown" for cell in self.nb.cells) > target_md_count:
            for i in range(len(self.nb.cells) - 1):
                first, second = self.nb.cells[i:i + 2]
                if first.cell_type == second.cell_type == "markdown":
                    first.source += "\n\n" + second.source
                    del self.nb.cells[i + 1]
                    break
            else:
                break
        for i, cell in enumerate(self.nb.cells):
            cell.id = hashlib.sha256(f"{self.variant}:{self.slug}:{i}:{cell.source}".encode()).hexdigest()[:12]
        self.nb.metadata["kernelspec"] = {"display_name": "Python 3", "language": "python", "name": "python3"}
        self.nb.metadata["jev_cookbook"] = {"chapter": self.slug, "source_path": self.path,
                                          "variant": self.variant,
                                          "generator": f"generators/build_{self.slug}_notebook.py",
                                          "live_validation": "offline_only_not_model_evidence" if self.is_offline else "pending"}
        nbf.validate(self.nb)
        base = OFFLINE_ROOT if self.is_offline else ROOT
        path = base / f"{FILENAMES.get(self.slug, self.slug + '_experiments')}.ipynb"
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as handle:
            nbf.write(self.nb, handle)
        return path


# ---------------------------------------------------------------------------
# 第四章（实战指南）18 本共用的部分。准备段只有这一份定义：客户端、替身、调用助手和
# 连通性测试的改动会同时作用到 18 本。每本的正文在 cookbooks/cNN_*.py 的 CELLS 里。
# ---------------------------------------------------------------------------

def md(text):
    return nbf.v4.new_markdown_cell(textwrap.dedent(text).strip())


def code(text):
    return nbf.v4.new_code_cell(textwrap.dedent(text).strip())


def cookbook_cover(spec, variant="online"):
    """封面：标题、官方原文与中文镜像、结构表、运行要求。"""
    title = spec.TITLE
    english = title[title.index("（") + 1:title.index("）")] if "（" in title and "）" in title else title
    if variant == "offline":
        rows = "\n".join(spec.STRUCTURE)
        return f"""# {title}（离线模拟版）

{OFFLINE_BANNER}针对官方文档 **[实战指南 · {english}]({OFFICIAL}{spec.DOC})** 的离线模拟实验笔记，
无需配置 `TYPESAFE_API_KEY` 即可跑通全部代码与分支路径。中文翻译版见
[datawhalechina.github.io/jev-cookbook]({CHINESE}{spec.DOC}/)。

需要运行默认在线版（调用真实 API），请打开 [`../../04_实战指南/{spec.FILENAME}.ipynb`](../../04_实战指南/{spec.FILENAME}.ipynb)。

## 笔记本结构

| 章节 | 内容 | 实验 |
|---|---|---|
{rows}

## 运行要求（离线模拟版）

- Python ≥ 3.10（官方 SDK 的要求）
- **无需 API Key**，不发起网络请求；所有答案来自本笔记内置的离线示例，仅用于理解流程与分支，**不作为真实模型准确率或校准依据**。

在本仓库 `main/` 目录创建环境并打开本文件：

```bash
./setup_env.sh
.venv/bin/jupyter lab "offline/04_实战指南/{spec.FILENAME}.ipynb"
```

Windows 把 `.venv/bin/` 换成 `.venv\\Scripts\\`。
"""
    rows = "\n".join(row.replace("、离线示例", "") for row in spec.STRUCTURE)
    return f"""# {title}

针对官方文档 **[实战指南 · {english}]({OFFICIAL}{spec.DOC})** 的可运行实验笔记，
用 TypeSafe API（Jev 模型）复刻核心流程并中文化。中文翻译版见
[datawhalechina.github.io/jev-cookbook]({CHINESE}{spec.DOC}/)。

{PENDING_STATUS}

## 笔记本结构

| 章节 | 内容 | 实验 |
|---|---|---|
{rows}

每个主题按固定节奏展开：**原理 → 理论根基 → 定义数据 → 定义问题 → 调用 → 解读结果**，
每个单元格只做一件事，可直接顺着跑完（{spec.CALLS}）。

## 运行要求（默认在线版）

- Python ≥ 3.10（官方 SDK 的要求）
- 一个 TypeSafe API Key（[console.typesafe.ai/keys](https://console.typesafe.ai/keys) 获取）
- **暂时没有密钥或网络受限？** 请直接使用专门的离线模拟版（无需密钥、可跑通全部分支）：[`../offline/04_实战指南/{spec.FILENAME}.ipynb`](../offline/04_实战指南/{spec.FILENAME}.ipynb)

在本仓库 `main/` 目录创建环境并打开本文件：

```bash
./setup_env.sh
export TYPESAFE_API_KEY=你的key
.venv/bin/jupyter lab "04_实战指南/{spec.FILENAME}.ipynb"
```

Windows 把 `.venv/bin/` 换成 `.venv\\Scripts\\`。

> 🔑 **API Key 安全提示**：本笔记从环境变量 `TYPESAFE_API_KEY` 读取密钥，
> **不要**把 Key 写进笔记本（尤其打算提交到公开仓库时）。
>
> 🈶 **关于语言**：实验全部使用中文 `state` 与中文提示词。选项 key
> （如 `billing`、`verified`）属于代码标识符，保持英文以便代码分支判断；
> 它们的**描述文字**（criteria 值）均为中文，模型据此理解语义。
"""


def cookbook_prep(variant="online", filename=""):
    """准备段：online 版只保留真实 API 所需代码；offline 版包含离线替身与模拟助手。"""
    if variant == "online":
        offline_hint = f"main/offline/04_实战指南/{filename}.ipynb" if filename else "main/offline/04_实战指南/"
        return [
            md("## 0. 准备"),
            md("### 0.1 安装依赖\n\n推荐先运行仓库的 `setup_env.sh`。只有当前内核缺少 SDK 时，本格才安装依赖。"),
            code('''import importlib.util
if importlib.util.find_spec("typesafe_sdk") is None:
    %pip install -q typesafe-sdk'''),
            md("""### 0.2 导入并创建客户端

- `Choice` / `Score` / `Noul`：三种问题原语的构造器（对应官方文档[原语](https://docs.typesafe.ai/primitives)一章）；
- `TypeSafeClient`：同步客户端，`model="jev-latest"` 表示官方旗舰模型的最新别名，实际版本以响应里的 `model` 为准；
- Key 只从环境变量 `TYPESAFE_API_KEY` 读取。"""),
            code(f'''import json
import os
import time

from typesafe_sdk import (
    Choice,                       # 选择题：从命名选项中选一个，返回 choice + probabilities + confidence
    Score,                        # 打分题：按有序量表打分，返回期望分 + probabilities + confidence
    Noul,                         # 是非题：返回"是"的概率（0~1），本身就是概率所以没有 confidence 字段
    NoulCriteria,                 # Noul 的可选判据：说明"是"与"否"各指什么
    TypeSafeClient,
)

API_KEY = os.environ.get("TYPESAFE_API_KEY", "")
if not API_KEY:
    raise RuntimeError(
        "未配置 TYPESAFE_API_KEY。请先在环境变量中设置密钥；"
        "如暂无密钥或网络受限，请改用离线模拟版：{offline_hint}"
    )
client = TypeSafeClient(api_key=API_KEY, model="jev-latest")
print("TYPESAFE_API_KEY：已配置（在线模式）")'''),
            md("""### 0.3 调用助手 `ts.call()`

对 `client.system_one(state, questions)` 的轻量封装，顺便统计本次运行的调用次数、服务端返回的模型版本与输入 token 合计。"""),
            code('''class TS:
    real_calls = 0             # 实验部分成功的真实请求次数（不含连通性检查）
    input_tokens = 0           # 这些请求计费的输入 token 合计
    model = None               # 服务端返回的模型版本

    @classmethod
    def call(cls, state, questions):
        response = client.system_one(state, questions)
        cls.real_calls += 1
        cls.model = response.model
        cls.input_tokens += response.usage.input_tokens
        return response


ts = TS()'''),
            md("""### 0.4 连通性测试

用一条最简单的是非题试连官方 API，确认密钥与网络正常。"""),
            code('''ping = client.system_one(
    "你好",
    {"is_greeting": Noul(instructions="这段文字是在打招呼吗？")},
)
print("✅ API 连通正常（模型：" + str(ping.model) + "）。后续单元格使用真实结果。")'''),
        ]
    return [
        md("## 0. 准备（离线模拟）"),
        md("### 0.1 安装依赖\n\n推荐先运行仓库的 `setup_env.sh`。只有当前内核缺少 SDK 时，本格才安装依赖。"),
        code('''import importlib.util
if importlib.util.find_spec("typesafe_sdk") is None:
    %pip install -q typesafe-sdk'''),
        md("""### 0.2 导入原语

- `Choice` / `Score` / `Noul`：三种问题原语的构造器（对应官方文档[原语](https://docs.typesafe.ai/primitives)一章）；
- 本文件为离线模拟版，不创建网络客户端、不读取密钥，直接使用本笔记内置的示例答案。"""),
        code('''import json
import os
import time

from typesafe_sdk import (
    Choice,                       # 选择题：从命名选项中选一个，返回 choice + probabilities + confidence
    Score,                        # 打分题：按有序量表打分，返回期望分 + probabilities + confidence
    Noul,                         # 是非题：返回"是"的概率（0~1），本身就是概率所以没有 confidence 字段
    NoulCriteria,                 # Noul 的可选判据：说明"是"与"否"各指什么
)

client = None
print("模式：离线模拟（无需 TYPESAFE_API_KEY）")'''),
        md("""### 0.3 离线示例用的两个替身类

没有密钥时，需要一个与官方 SDK 响应对象**同构**的替身，让后面的代码不用改。官方 `SystemOneResponse` 的访问方式是：

| 访问方式 | 返回 |
|---|---|
| `resp.answers["名称"]` | 全部答案（按问题名） |
| `resp.choices["名称"]` | 选择题答案：`.choice` `.confidence` `.probabilities` |
| `resp.scores["名称"]` | 打分题答案：`.score` `.confidence` `.legend` `.probabilities` |
| `resp.nouls["名称"]` | 是非题答案：`.noul`（本身就是概率，无 confidence） |
| `resp.usage.input_tokens` | 本次请求计费的输入 token 数 |

下面的替身类暴露相同的属性，仅用于离线模式。每本笔记的离线示例用三个构造器写成，保证示例内部一致：
Choice 的标签是分布里的最大项，`confidence` 按文档给出的 Choice 公式 `(K × p_max − 1) / (K − 1)` 从分布算出；
Score 的期望分和 `confidence` 也都从分布算出，公式同样来自官方置信度页：概率离最可能级别越远，置信度被扣得越多。
选项很多时，用 `spread()` 构造一份覆盖全部选项的分布。"""),
        code('''class _FakeAnswer:
    """单个答案的替身：按需挂属性（choice/score/noul/confidence/...）。"""

    def __init__(self, type_, **kw):
        self.type = type_
        for k, v in kw.items():
            setattr(self, k, v)


class _FakeResponse:
    """整个响应的替身：与 SystemOneResponse 同构（answers/nouls/choices/scores/usage）。"""

    def __init__(self, answers):
        self.answers = answers
        self.nouls = {k: v for k, v in answers.items() if v.type == "noul"}
        self.choices = {k: v for k, v in answers.items() if v.type == "choice"}
        self.scores = {k: v for k, v in answers.items() if v.type == "score"}
        self.model = "jev-latest(离线示例)"
        self.usage = _FakeAnswer("usage", input_tokens=0, output_tokens=0)


def fake_noul(probability):
    """Noul 的离线示例答案。"""
    return _FakeAnswer("noul", noul=probability)


def fake_choice(probabilities):
    """Choice 的离线示例：标签取分布的最大项，confidence 按公式从分布算出。"""
    k = len(probabilities)
    return _FakeAnswer("choice", choice=max(probabilities, key=probabilities.get),
                       probabilities=dict(probabilities),
                       confidence=(k * max(probabilities.values()) - 1) / (k - 1))


def score_confidence(probabilities):
    """Score 的 confidence（官方公式）：概率离最可能级别越远，扣得越多；摊得比均匀分布还开时记 0。"""
    levels = sorted(probabilities)
    peak = max(levels, key=probabilities.get)
    spread = sum(p * abs(level - peak) for level, p in probabilities.items())
    even = sum(abs(level - (len(levels) - 1) / 2) for level in levels) / len(levels)
    return max(0.0, 1 - spread / even)


def fake_score(probabilities, legend):
    """Score 的离线示例：期望分和 confidence 都由分布按官方公式算出。"""
    return _FakeAnswer("score", score=sum(level * p for level, p in probabilities.items()),
                       probabilities=dict(probabilities), legend=dict(enumerate(legend)),
                       confidence=round(score_confidence(probabilities), 4))


def spread(options, chosen, probability):
    """构造一份覆盖全部选项的分布：选中的选项占 probability，其余平均分给其他选项，总和为 1。"""
    options = list(options)
    if chosen not in options:
        raise ValueError(f"示例选中的选项 {chosen!r} 不在选项里：{options}")
    others = [option for option in options if option != chosen]
    share = (1 - probability) / len(others)
    return {option: probability if option == chosen else share for option in options}'''),
        md("""### 0.4 调用助手 `ts.call()`

离线模拟版的调用入口：不发起网络请求，按 `key` 从本笔记内置的离线示例取答案。
改过输入、找不到对应的示例时抛出 `OfflineSampleMissing`，提示输入与示例不匹配，而不是悄悄借用别的答案。"""),
        code('''class OfflineSampleMissing(RuntimeError):
    """离线模式下找不到与当前输入对应的示例答案。"""


class TS:
    offline = True
    _warned = False            # 完整警告只打印一次，之后每次调用打印短标记
    real_calls = 0             # 离线版不发起真实请求
    input_tokens = 0
    model = None

    @classmethod
    def call(cls, state, questions, offline_samples=None, key=None):
        if cls._warned:
            print("⚠️ （离线示例）")
        else:
            cls._warned = True
            print("⚠️  离线模拟版：以下数值是本笔记内置示例，不是真实模型输出。")
        answers = None if offline_samples is None else (offline_samples if key is None else offline_samples.get(key))
        missing = set(questions) - set(answers or {})
        if answers is None or missing:
            if key is None:
                which = "这次输入"
            elif isinstance(key, tuple):
                which = "、".join(f"「{part}」" for part in key)
            else:
                which = f"「{key}」"
            raise OfflineSampleMissing(
                f"离线示例里没有{which}的答案（缺：{sorted(missing) or '全部'}）。"
                "示例只覆盖本笔记内置的输入；如需尝试自定义输入，"
                "请配置 TYPESAFE_API_KEY 后运行默认在线版。")
        return _FakeResponse(answers)


ts = TS()'''),
        md("""### 0.5 离线运行说明

本文件为离线模拟版，不发起 API 请求，后续单元格全部使用本笔记内置示例。"""),
        code('''print("⚠️  离线模拟模式：以下实验使用本笔记内置示例，代码分支与在线版一致。")
print("    需要调用真实 Jev API 时，请打开 main/04_实战指南/ 下的默认在线版。")'''),
    ]


def cookbook_audit(variant="online"):
    """末尾的执行记录：模式、真实请求次数、模型版本与输入 token 合计。这一格带 execution-audit 标签。"""
    mode_expr = '"offline"' if variant == "offline" else '"live"'
    cell = code(f'''from datetime import datetime, timezone

print(json.dumps({{
    "kind": "jev_cookbook_execution_audit",
    "date_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
    "mode": {mode_expr},
    "real_calls": TS.real_calls,
    "model": TS.model,
    "input_tokens": TS.input_tokens,
}}, ensure_ascii=False, indent=2))''')
    cell.metadata["tags"] = ["execution-audit"]
    note = ("离线示例只说明代码路径能走通，不是模型证据。"
            if variant == "offline"
            else "下面的 JSON 由本次在线运行计算：`real_calls` 是实验部分成功的真实请求次数（不含连通性检查）；`model` 是服务端返回的模型版本。")
    return [
        md(f"""## 附录：本次执行记录

{note}"""),
        cell,
    ]
