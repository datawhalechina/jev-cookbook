"""生成架构模式章：推测性扇出、置信度门控路由、复合评分、意图路由。

四个模式都复刻官方文档的示例并中文化。离线示例按官方示例拟制并保证内部一致（分数是分布的期望、
置信度由公式算出）；分支用固定答案逐条检查；真实运行观察到什么，由输出和覆盖统计说话。
"""
from notebook_support import Chapter, notebook_link, sources

DOC = "https://docs.typesafe.ai"


def build(variant="online"):
    c = Chapter("patterns", "TypeSafe 架构模式实验（Architectural Patterns Lab）", "patterns",
                "把扇出、置信度门控、复合评分和意图路由四种模式各自跑一遍：一次请求多个问题、按置信度决定是否行动、"
                "在代码里加权组合评分、把请求路由到最合适的处理器。",
                "| 📖 理论速览 | System One、请求模型、问题解剖、三种架构、官方五条概要 |\n"
                "| 1 | 推测性扇出：中文工单分诊（五问批量、投机问题、批量对逐条） |\n"
                "| 2 | 置信度门控路由：语音银行指令 |\n"
                "| 3 | 复合评分：中文简历筛选，两套权重 |\n"
                "| 4 | 意图路由：客服消息路由器 |", calls=18, variant=variant)
    c.prepare()
    c.mode_code(
        '''from types import SimpleNamespace

SEVERITY_LEVELS = ["外观问题；不影响功能", "功能受损或降级；存在变通方案", "阻塞性问题；没有任何变通方案"]


def cell(value, width):
    """按显示宽度补空格：中文占两格，直接用 :<n 对不齐。"""
    import unicodedata
    text = str(value)
    shown = sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in text)
    return text + " " * max(0, width - shown)''',
        '''# 各节的输入在各自的章节里定义；离线示例紧跟在输入后面，以输入的原文为键。
OFFLINE = {}

SEVERITY_LEVELS = ["外观问题；不影响功能", "功能受损或降级；存在变通方案", "阻塞性问题；没有任何变通方案"]


def cell(value, width):
    """按显示宽度补空格：中文占两格，直接用 :<n 对不齐。"""
    import unicodedata
    text = str(value)
    shown = sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in text)
    return text + " " * max(0, width - shown)''',
    )

    # ── 理论速览 ─────────────────────────────────────────────────
    c.md(f"""## 📖 理论速览：读懂实验需要的核心概念

以下内容提炼自官方文档的概念章节（[System One]({DOC}/concepts/system-one) · [状态]({DOC}/concepts/state) ·
[原语]({DOC}/primitives) · [置信度]({DOC}/confidence) · [如何构建]({DOC}/concepts/how-to-build-with-system-one)）。

### System One：为软件做决策的“系统 1”

名称源自丹尼尔·卡尼曼在《思考，快与慢》中推广的概念：**系统 1 思维快速而直观，系统 2 更慢、更审慎**。
System One 模型就是 AI 中的“系统 1”——它和 LLM 一样能理解自然语言，但不撰写回复、不产出代码、
不生成推理过程解释，只返回**类型化的决策和概率**。

它有两条关键性质：

- **校准**：模型概率针对实际结果优化，以反映真实的不确定性。校准是在**成组的预测**上度量的——它并不保证单个答案一定正确；
- **受限输出**：答案空间由你通过原语定义，模型只能在给定选项里表态。

| 原语 | 回答什么 | 返回 |
|---|---|---|
| Choice | 这些选项中的哪一个？ | `choice` + `probabilities` + `confidence` |
| Score | 落在量表的哪一级？ | `score` + `legend` + `probabilities` + `confidence` |
| Noul | 这是否为真？ | `noul`（0–1，“是”的概率本身，没有单独的 confidence） |

延迟：官方文档以「实时速度」描述 Jev；具体的端到端耗时随网络和请求大小变化，以每次运行的执行记录为准，本笔记不引用一个固定的毫秒数。

### 请求模型：状态 + 问题 → 类型化答案

**状态（state）**是你要求模型评估的内容——一条客服消息、一段文字，或应用当前的状况。
可以把它想象成“在请专家小组做判断之前呈给他们的材料”：

| 格式 | 适用情形 | 示例 |
|---|---|---|
| 字符串 | 一条消息、一篇文章 | `"我的卡被重复扣款了。"` |
| 对象 | 具名字段、相关记录 | `{{"message": "...", "order_id": "A-104"}}` |
| 数组 | 一系列消息或记录 | `["Hi", "客户号 TS1337", "我的卡被重复扣款了"]` |

**每个请求里，所有问题看到的是同一个状态，被独立评估，答案以你选的 ID 返回。**
输入也可以是图像（需要请求开关，见本仓库的状态一章）。

### 一个问题的解剖

每个问题 = `ID` + `type` + `instructions`（Choice/Score 另有 `criteria`）：

- **ID**：你自己选的键，用于在响应中标识答案；
- **type**：`choice` / `score` / `noul` 之一；
- **instructions**：就状态提出的完整问题，是放置评估逻辑的地方；
- **criteria**：可能的答案——Choice 是选项映射，Score 是有序级别列表，Noul 是对“是/否”的可选澄清。

> 💡 官方提示：**问题 ID 是给你代码用的，不会被发送给模型**。即使 ID 看起来不言自明，也要在 `instructions` 里写出完整的问题。

### 三种软件架构：四种模式存在的意义

| 架构 | 特点 |
|---|---|
| 传统软件 | 简单原语构成的复杂决策树；可靠但读不懂非结构化数据 |
| LLM 智能体 | 自行选择下一步；有人监督时不错，每次循环都带来新的脱轨风险 |
| **AI 驱动的软件** | **代码负责确定性工作并掌控控制流**；模型只出现在需要可编程常识、需要解读非结构化数据的地方，每个 AI 任务保持原子且受限 |

官方概要五条（后面四个模式全是它的展开）：

1. 把控制流、确定性规则和副作用保留在代码中；
2. 把宽泛的判断拆解为**狭窄的、类型化的问题**，给出明确的 instructions 与 criteria；
3. 只给每个问题提供它所需的上下文；
4. 利用**概率与置信度**来行动、请求人工审核或升级处理；
5. 把相互独立的问题**一起提出**，然后在代码中组合它们的答案。""")

    # ── 1. 推测性扇出 ─────────────────────────────────────────────
    c.md(f"""## 1. 推测性扇出（Speculative fan-out）

> 在单次调用中发送多个问题——包括你**不确定会不会用到**的“投机”问题——并让你的代码决定哪些是相关的。

**为什么值得这么做？**

- 所有问题在同一次请求里**并行评估**，多问几个对响应时间几乎没有影响，只多花这些问题的 token；
- 传统做法“先问类别、再按需追问”需要串行等待，而扇出把可能的追问**提前**一起发出，
  事后把不需要的答案**直接忽略**即可——忽略一个答案没有任何成本；
- 官方的[并行问题实战指南]({DOC}/cookbooks/parallel_questions)用一份约 54,000 字符的 GDPR 词条、13 个问题测得：
  合并成一次调用比拆成 13 次便宜 12.2 倍、快 10 倍，答案完全相同（`jev-1.12`，2026-09，5 次运行取平均，逐条的耗时按串行相加）。
  1.6 节在本节的短工单上自己量一遍。

**场景**（复刻文档示例，中文化）：一条客服工单进来，需要判断它的类别；
如果碰巧是缺陷报告，还需要严重程度；如果是账单问题，还需要知道用户是否要求退款……
这些“如果”对应的问题全部一次发出。""")
    c.step("### 1.1 定义工单（state）\n\n`state` 是模型要判断的**原始材料**——这里是一条支持工单，故意写得很“杂”：重复扣款、登录问题和新功能需求都提到了。",
           '''TICKET = (
    "你好，我上周四下的订单（#98423）被重复扣了两次款。另外网站更新之后我的账号一直"
    "登录不上，要是能支持 Apple Pay 就太好了。说实话挺让人生气的。"
)''')
    c.step("### 1.2 定义 5 个问题\n\n5 个问题里只有 `category` 是**当前必须**的，其余 4 个都是“投机”问题：\n\n"
           "| 问题 | 类型 | 什么时候有用 |\n|---|---|---|\n"
           "| `category` | Choice | 决定工单路由方向 |\n"
           "| `bug_severity` | Score | 仅当类别是缺陷报告时需要 |\n"
           "| `has_reproducible_steps` | Noul | 仅当类别是缺陷报告时需要 |\n"
           "| `refund_requested` | Noul | 仅当类别是账单问题时需要 |\n"
           "| `frustration` | Score | 任何类别都可用来决定是否插队人工 |",
           '''TICKET_QUESTIONS = {
    "category": Choice(
        instructions="判断这条支持工单的大类",
        criteria={
            "bug_report": "用户报告产品损坏或出现错误",
            "billing": "扣款、发票、退款、订阅",
            "feature_request": "用户请求新功能",
            "account": "登录、权限、个人资料、安全",
        },
    ),
    "bug_severity": Score(instructions="所报告问题的严重程度", criteria=SEVERITY_LEVELS),
    "has_reproducible_steps": Noul(instructions="用户描述了具体的问题复现步骤"),
    "refund_requested": Noul(instructions="用户明确要求退款或补偿"),
    "frustration": Score(instructions="用户表现出的挫败程度",
                         criteria=["平静、就事论事", "有些沮丧但仍然礼貌", "非常愤怒，使用强语言或威胁离开"]),
}''')
    c.offline_step("离线示例：分数是分布的期望（0 × 0.05 + 1 × 0.26 + 2 × 0.69 = 1.64），置信度由分布算出。", '''OFFLINE[TICKET] = {
    "category": fake_choice({"billing": 0.84, "bug_report": 0.09, "account": 0.07, "feature_request": 0.0}),
    "bug_severity": fake_score({0: 0.05, 1: 0.26, 2: 0.69}, SEVERITY_LEVELS),
    "has_reproducible_steps": fake_noul(0.11),
    "refund_requested": fake_noul(0.18),
    "frustration": fake_score({0: 0.0, 1: 1.0, 2: 0.0}, TICKET_QUESTIONS["frustration"].criteria),
}''')
    c.mode_step("### 1.3 发起调用（1 次请求，5 个问题）",
                '''ticket_resp = ts.call(TICKET, TICKET_QUESTIONS, "五问批量")
batch_tokens = ticket_resp.usage.input_tokens
print("模型:", ticket_resp.model, "| 计费 input_tokens:", batch_tokens)''',
                '''ticket_resp = ts.call(TICKET, TICKET_QUESTIONS, sample_for(OFFLINE, TICKET), "五问批量")
batch_tokens = ticket_resp.usage.input_tokens
print("模型:", ticket_resp.model, "| 计费 input_tokens:", batch_tokens)''')
    c.step("### 1.4 查看全部答案\n\n选择题给出完整概率分布，而不只是一个获胜选项；打分题的 `score` 是概率加权期望值，可以是小数；是非题的 `noul` 值本身就是“是”的概率。",
           '''for name, a in ticket_resp.answers.items():
    if a.type == "choice":
        print(f"  {name:24} choice={a.choice:<12} confidence={a.confidence:.2f}  {a.probabilities}")
    elif a.type == "score":
        print(f"  {name:24} score={a.score:.2f}         confidence={a.confidence:.2f}  {a.probabilities}")
    else:
        print(f"  {name:24} noul={a.noul:.2f}")''')
    c.step("### 1.5 投机的兑现：代码只取当前分支需要的答案\n\n"
           "分类结果决定读哪几个答案：缺陷报告读严重度和复现步骤，账单问题读退款信号，功能请求只登记。"
           "类别本身不确定时先交人工（这一条是本教程加的门槛）。", '''MANUAL_BELOW = 0.5   # 类别置信度低于它：不猜，交人工分诊


def triage(response):
    category = response.answers["category"]
    answers = response.answers
    if category.confidence < MANUAL_BELOW:
        return {"route": "人工分诊", "reason": f"类别置信度 {category.confidence:.2f} < {MANUAL_BELOW}"}
    if category.choice == "bug_report":
        severe = answers["bug_severity"].score > 1.5 and answers["has_reproducible_steps"].noul > 0.6
        return {"route": "工程组·高优先级" if severe else "工程组·待办",
                "read": ["bug_severity", "has_reproducible_steps"]}
    if category.choice == "billing":
        refund = answers["refund_requested"].noul > 0.7
        return {"route": "账单组" + ("·标记可能需退款" if refund else ""), "read": ["refund_requested"]}
    if category.choice == "feature_request":
        return {"route": "需求池", "read": []}
    return {"route": "账号支持", "read": []}


decision = triage(ticket_resp)
if ticket_resp.answers["frustration"].score > 1.5:
    decision["priority"] = "插队人工队列"
print(json.dumps(decision, ensure_ascii=False))
print("未读取的答案：", sorted(set(TICKET_QUESTIONS) - set(decision.get("read", [])) - {"category", "frustration"}))''')
    c.md("**观察与理解：** 问题的全集由请求确定，答案的子集由代码按需取用。离线示例里类别是账单，所以严重度和复现步骤两个投机答案没有被读取；"
         "真实运行时类别落在哪一支、读到哪几个答案，以实际输出为准。")
    c.mode_step("用固定答案把四个类别和人工分派各走一遍（不发请求）。",
                '''def fixed(category, confidence_p):
    n = len(TICKET_QUESTIONS["category"].criteria)
    conf = round((confidence_p - 1 / n) / (1 - 1 / n), 4)
    return SimpleNamespace(answers={
        "category": SimpleNamespace(choice=category, confidence=conf),
        "bug_severity": SimpleNamespace(score=1.9, confidence=0.85),
        "has_reproducible_steps": SimpleNamespace(noul=0.9),
        "refund_requested": SimpleNamespace(noul=0.9),
        "frustration": SimpleNamespace(score=0.0, confidence=1.0),
    })


for label, response in [
    ("缺陷报告，严重且可复现", fixed("bug_report", 0.99)),
    ("账单问题，要求退款", fixed("billing", 0.99)),
    ("功能请求", fixed("feature_request", 0.99)),
    ("账号问题", fixed("account", 0.99)),
    ("类别不确定（最大概率 0.49）", fixed("billing", 0.49)),
]:
    print(f"{label} → {triage(response)['route']}")''',
                '''def fixed(category, confidence_p):
    others = [k for k in TICKET_QUESTIONS["category"].criteria if k != category]
    share = (1 - confidence_p) / len(others)
    return _FakeResponse({
        "category": fake_choice({k: confidence_p if k == category else share
                                 for k in TICKET_QUESTIONS["category"].criteria}),
        "bug_severity": fake_score({0: 0.0, 1: 0.1, 2: 0.9}, SEVERITY_LEVELS),
        "has_reproducible_steps": fake_noul(0.9), "refund_requested": fake_noul(0.9),
        "frustration": fake_score({0: 1.0, 1: 0.0, 2: 0.0}, TICKET_QUESTIONS["frustration"].criteria)})


for label, response in [
    ("缺陷报告，严重且可复现", fixed("bug_report", 0.99)),
    ("账单问题，要求退款", fixed("billing", 0.99)),
    ("功能请求", fixed("feature_request", 0.99)),
    ("账号问题", fixed("account", 0.99)),
    ("类别不确定（最大概率 0.49）", fixed("billing", 0.49)),
]:
    print(f"{label} → {triage(response)['route']}")''', tags=["fixed-responses"])
    c.mode_step("### 1.6 实测：批量对逐条\n\n同样的 5 个问题分 5 次单独请求，每个单独的请求都要再带一遍完整的 state。",
                '''single = {
    name: ts.call(TICKET, {name: question}, "逐条·" + name)
    for name, question in TICKET_QUESTIONS.items()
}
single_total = sum(r.usage.input_tokens for r in single.values())


def close_enough(name):
    batch, alone = ticket_resp.answers[name], single[name].answers[name]
    if batch.type == "choice":
        return batch.choice == alone.choice
    if batch.type == "score":
        return math.isclose(batch.score, alone.score, abs_tol=0.1)
    return math.isclose(batch.noul, alone.noul, abs_tol=0.1)


print(f"逐条与批量答案相近的有 {sum(close_enough(name) for name in TICKET_QUESTIONS)} / 5 个"
      "（Choice 看标签是否相同，Score、Noul 看数值是否相差不到 0.1）")
print(f"批量 1 次 {batch_tokens} 个输入 token；逐条 5 次合计 {single_total} 个，逐条是批量的 {single_total / batch_tokens:.2f} 倍")''',
                '''single = {
    name: ts.call(TICKET, {name: question}, {name: sample_for(OFFLINE, TICKET)[name]}, "逐条·" + name)
    for name, question in TICKET_QUESTIONS.items()
}
single_total = sum(r.usage.input_tokens for r in single.values())


def close_enough(name):
    batch, alone = ticket_resp.answers[name], single[name].answers[name]
    if batch.type == "choice":
        return batch.choice == alone.choice
    if batch.type == "score":
        return math.isclose(batch.score, alone.score, abs_tol=0.1)
    return math.isclose(batch.noul, alone.noul, abs_tol=0.1)


print(f"逐条与批量答案相近的有 {sum(close_enough(name) for name in TICKET_QUESTIONS)} / 5 个"
      "（Choice 看标签是否相同，Score、Noul 看数值是否相差不到 0.1）")
print("离线示例没有 token 计量（记为 0 表示未测量），不做比较。")''')
    c.md("**观察与理解：** 逐条更贵，因为 `state` 随每次请求重复发送；倍数取决于 state 相对问题有多大。官方 13 问实验的 12.2 倍来自一份约 54,000 字符的长文档，"
         "本节这条短工单的倍数会小得多，以本次输出为准。耗时受网络影响大，单次计时只作参考。")

    # ── 2. 置信度门控 ─────────────────────────────────────────────
    c.md(f"""## 2. 置信度门控路由（Confidence-gated routing）

> 答案告诉你**是什么**；置信度告诉你**要不要行动**。

官方[按置信度路由]({DOC}/patterns/confidence-routing)页用语音银行给出一个双阈值设计：

| 条件（三个选项的 Choice） | 动作 | 理由 |
|---|---|---|
| confidence < 0.6（任何意图） | 转人工 | 模型真的不确定，别猜 |
| `check_balance`，≥ 0.6 | 直接执行 | 低风险：错了不过是再听一遍余额 |
| `approve_transfer`，0.6 – 0.85 | 请用户确认 | 高风险 + 中等置信度，先核实 |
| `approve_transfer`，> 0.85 | 确认后执行 | 高风险 + 高置信度 |
| `other` | 转人工 | 不是可以自动执行的银行操作 |

**核心思想：阈值跟着操作的风险走，而不是一个全局数字。** 同一个置信度，对“播报余额”足够行动，对“转出钱”就必须再确认。
三个选项时 confidence 0.6 相当于最大概率 0.733，0.85 相当于 0.9（公式见置信度一章）。""")
    c.step("### 2.1 定义四条语音指令\n\n覆盖四种情况：**明确低风险**、**明确高风险**、**与银行业务无关**、**语义含糊**（“行，就按你说的办”——“说的”是哪件事？）。",
           '''BANK_COMMANDS = [
    "帮我查一下储蓄卡余额",
    "请批准那笔待确认的转账",
    "来点爵士乐吧",
    "行，就按你说的办",
]''')
    c.step("### 2.2 定义意图分类题\n\n`other` 选项是关键——给模型一个“都不是”的出口，它才不会硬把无关或含糊的指令塞进业务意图里。",
           '''BANK_QUESTIONS = {"intent": Choice(
    instructions="用户想执行什么操作？",
    criteria={"check_balance": "查询账户余额", "approve_transfer": "批准待确认的转账", "other": "其他事情"})}''')
    c.offline_step("离线示例：低风险高置信、高风险中等置信、无关、含糊各一例（键为原始指令文本）。", '''OFFLINE.update({
    "帮我查一下储蓄卡余额": {"intent": fake_choice({"check_balance": 1.0, "approve_transfer": 0.0, "other": 0.0})},
    "请批准那笔待确认的转账": {"intent": fake_choice({"approve_transfer": 0.88, "other": 0.08, "check_balance": 0.04})},
    "来点爵士乐吧": {"intent": fake_choice({"other": 1.0, "check_balance": 0.0, "approve_transfer": 0.0})},
    "行，就按你说的办": {"intent": fake_choice({"other": 0.55, "approve_transfer": 0.43, "check_balance": 0.02})},
})''')
    c.step("### 2.3 定义门控函数\n\n把上面的阈值表逐行翻译成代码。函数只依赖两个东西：分类结果与置信度，并把走这条路的理由一起返回。",
           '''def handle_bank_command(answer):
    if answer.confidence < 0.6:
        return "转人工", f"置信度 {answer.confidence:.2f} < 0.6"
    if answer.choice == "check_balance":
        return "直接播报余额", "低风险，置信度 0.6 足够"
    if answer.choice == "approve_transfer":
        if answer.confidence > 0.85:
            return "确认后执行", "高风险，置信度 > 0.85"
        return "请用户确认", f"高风险，置信度 {answer.confidence:.2f} 未超过 0.85"
    return "转人工", "不是可以自动执行的银行操作"''')
    c.mode_step("### 2.4 运行：每条指令是一个独立的 state，各发一次请求。",
                '''bank_answers = []
for index, command in enumerate(BANK_COMMANDS, 1):
    answer = ts.call(command, BANK_QUESTIONS, f"语音银行·{index}").answers["intent"]
    bank_answers.append(answer)
    action, reason = handle_bank_command(answer)
    print(f"「{command}」 intent={answer.choice}（confidence={answer.confidence:.2f}）→ {action}；{reason}")''',
                '''bank_answers = []
for index, command in enumerate(BANK_COMMANDS, 1):
    answer = ts.call(command, BANK_QUESTIONS, sample_for(OFFLINE, command), f"语音银行·{index}").answers["intent"]
    bank_answers.append(answer)
    action, reason = handle_bank_command(answer)
    print(f"「{command}」 intent={answer.choice}（confidence={answer.confidence:.2f}）→ {action}；{reason}")''')
    c.mode_step("用固定答案把每一档和两个阈值的两侧各走一遍（不发请求）。",
                '''def bank(intent, p):
    n = len(BANK_QUESTIONS["intent"].criteria)
    return SimpleNamespace(choice=intent, confidence=round((p - 1 / n) / (1 - 1 / n), 4))


for label, answer in [
    ("check_balance，最大概率 0.72", bank("check_balance", 0.72)),    # confidence 0.58 → 转人工
    ("check_balance，最大概率 0.74", bank("check_balance", 0.74)),    # confidence 0.61 → 直接播报
    ("approve_transfer，最大概率 0.74", bank("approve_transfer", 0.74)),   # 0.61 → 请用户确认
    ("approve_transfer，最大概率 0.90", bank("approve_transfer", 0.90)),   # 0.85 → 请用户确认
    ("approve_transfer，最大概率 0.91", bank("approve_transfer", 0.91)),   # 0.865 → 确认后执行
    ("other，最大概率 0.99", bank("other", 0.99)),
]:
    print(f"{label}: confidence={answer.confidence:.4f} → {handle_bank_command(answer)[0]}")''',
                '''def bank(intent, p):
    others = [k for k in BANK_QUESTIONS["intent"].criteria if k != intent]
    share = (1 - p) / len(others)
    return fake_choice({k: p if k == intent else share for k in BANK_QUESTIONS["intent"].criteria})


for label, answer in [
    ("check_balance，最大概率 0.72", bank("check_balance", 0.72)),    # confidence 0.59 → 转人工
    ("check_balance，最大概率 0.74", bank("check_balance", 0.74)),    # confidence 0.60 → 直接播报
    ("approve_transfer，最大概率 0.74", bank("approve_transfer", 0.74)),   # 0.60 → 请用户确认
    ("approve_transfer，最大概率 0.90", bank("approve_transfer", 0.90)),   # 0.85 → 请用户确认
    ("approve_transfer，最大概率 0.91", bank("approve_transfer", 0.91)),   # 0.86 → 确认后执行
    ("other，最大概率 0.99", bank("other", 0.99)),
]:
    print(f"{label}: confidence={answer.confidence:.4f} → {handle_bank_command(answer)[0]}")''', tags=["fixed-responses"])
    c.step("统计本次运行里四种动作各出现了几次。", '''from collections import Counter

for action, count in sorted(Counter(handle_bank_command(a)[0] for a in bank_answers).items()):
    print(f"  {action}：{count} 次")''',
           "模型对说得清楚的指令往往非常确定，说不清的直接落到别的选项，「请用户确认」这一档在真实运行里可能一次都碰不到——这是有效的观察：中间档是为模型行为分布变化预留的安全网，代码路径要备好。")
    c.md("**观察与理解：** 无关或含糊的指令应当被 `other` 接住或被下限拦下；高风险操作即使置信度不低也要过更高的门槛。"
         "本次运行里哪些指令落在哪一档，看上面的输出；哪一档没有出现，也如实记录。")

    # ── 3. 复合评分 ───────────────────────────────────────────────
    c.md(f"""## 3. 复合评分（Composite scoring）

> 把一个复杂判断拆成**原子化的评分**，再与你在代码中掌控的**权重**组合。

**为什么值得这么做？**

- 直接让模型“给这个人打个综合分”，等于把你的用人标准埋进提示词里，换岗位就要重写；
- 拆成原子维度后，模型只做它擅长的**客观评估**（每个维度独立打分，互不干扰），
  而权重（多看重管理、多看重架构）完全留在你的代码里；
- 换岗位 = 换一组权重，评分结果可以复用，不用重新调用模型。

**关于 score 的返回值**：`score` 不是整数档位，而是概率加权的**期望值**（例如 3.42 表示
模型认为介于第 3、4 档之间且略偏 4 档）。做加权前先把各维度除以最高档归一化到 0–1。
置信度描述的是模型答案的确定性，并不保证答案一定正确；评分是模型对简历的判断，不是经过核实的经历。

**场景**（复刻文档示例，中文化）：3 份工程岗简历，4 个维度（Python 深度 / 团队管理 /
系统设计 / 泛用工程），分别按“资深 IC”和“工程经理”两套权重排序。""")
    c.step("### 3.1 定义候选人简历", '''RESUMES = {
    "张伟（资深 IC 型）": (
        "资深后端工程师，某被广泛使用的 Python ORM 的核心贡献者；"
        "设计过跨区域支付平台的分片架构。非正式地指导初级工程师，"
        "比起做管理更倾向亲自写架构方案。"),
    "李强（管理者型）": (
        "工程经理，管理经验 6 年，目前带 3 个团队。"
        "入行时是 Python 开发，现在仍每周参与代码评审。"
        "主导过单体应用向微服务的迁移，横跨两个业务域。"),
    "王雪（均衡成长型）": (
        "4 年经验。Python 是她的主力语言，写过多个服务和内部工具。"
        "3 人功能小组的技术负责人。参与设计过内部的"
        "事件驱动流水线，喜欢身兼多职。"),
}''')
    c.step("### 3.2 定义 4 维评分量表\n\n每个维度一道 `Score` 题、5 档描述量表（第 0 档最低，第 4 档最高）。4 道题放在**同一次请求**里并行评——这其实就是模式 1 的扇出。",
           '''RUBRIC_QUESTIONS = {
    "python_depth": Score(instructions="根据这份简历，候选人的 Python 功底有多深？", criteria=[
        "未提及 Python 经验", "仅提到，没有细节", "在项目中使用过，有一些具体细节",
        "主力语言，参与过多个项目", "深厚功底：架构、性能优化、类库建设"]),
    "team_leadership": Score(instructions="候选人在管理或领导工程团队方面有多少经验？", criteria=[
        "未提及管理经验", "非正式的导师角色或技术负责人", "带领过小团队或项目",
        "管理过有直属汇报的团队", "管理过多个团队或整个工程部门"]),
    "system_design": Score(instructions="候选人在设计大规模或分布式系统方面有多少经验？", criteria=[
        "未提及架构工作", "参与过设计讨论", "设计过较大系统中的局部组件",
        "主导过重要系统的架构", "跨多个领域设计过大规模系统"]),
    "generalist": Score(instructions="候选人在工程技术栈上的泛化程度如何？", criteria=[
        "只深耕一个领域", "能胜任两个相邻领域", "能在后端、工具链、基础设施之间灵活贡献",
        "很强的多面手，任何方向都能快速上手", "在 4 个以上不同领域交付过成果"]),
}
DIMS = list(RUBRIC_QUESTIONS)''')
    c.offline_step("离线示例：每维给一份分布（未列出的级别为 0），期望分为演示评分；键是原始简历文本。", '''OFFLINE.update({
    ("资深后端工程师，某被广泛使用的 Python ORM 的核心贡献者；设计过跨区域支付平台的分片架构。非正式地指导初级工程师，比起做管理更倾向亲自写架构方案。"): {
        dim: fake_score(p, RUBRIC_QUESTIONS[dim].criteria) for dim, p in zip(DIMS, [{4: 1.0}, {1: 1.0}, {2: 0.2, 3: 0.8}, {1: 0.9, 2: 0.1}])
    },
    ("工程经理，管理经验 6 年，目前带 3 个团队。入行时是 Python 开发，现在仍每周参与代码评审。主导过单体应用向微服务的迁移，横跨两个业务域。"): {
        dim: fake_score(p, RUBRIC_QUESTIONS[dim].criteria) for dim, p in zip(DIMS, [{1: 1.0}, {4: 1.0}, {3: 0.5, 4: 0.5}, {1: 0.2, 2: 0.8}])
    },
    ("4 年经验。Python 是她的主力语言，写过多个服务和内部工具。3 人功能小组的技术负责人。参与设计过内部的事件驱动流水线，喜欢身兼多职。"): {
        dim: fake_score(p, RUBRIC_QUESTIONS[dim].criteria) for dim, p in zip(DIMS, [{2: 0.1, 3: 0.9}, {1: 0.6, 2: 0.4}, {1: 0.8, 2: 0.2}, {2: 1.0}])
    },
})''')
    c.mode_step("### 3.3 逐人评分：每位候选人一次请求（4 道题并行），收集 4 个维度的原始分（0–4）。",
                '''raw_scores = {}
for index, (name, resume) in enumerate(RESUMES.items(), 1):
    resp = ts.call(resume, RUBRIC_QUESTIONS, f"简历评分·{index}")
    raw_scores[name] = {dim: resp.scores[dim].score for dim in DIMS}

print("原始评分（0–4，概率加权期望值）")
print(cell("候选人", 20) + "".join(cell(dim, 18) for dim in DIMS))
for name in RESUMES:
    print(cell(name, 20) + "".join(cell(f"{raw_scores[name][dim]:.2f}", 18) for dim in DIMS))''',
                '''raw_scores = {}
for index, (name, resume) in enumerate(RESUMES.items(), 1):
    resp = ts.call(resume, RUBRIC_QUESTIONS, sample_for(OFFLINE, resume), f"简历评分·{index}")
    raw_scores[name] = {dim: resp.scores[dim].score for dim in DIMS}

print("原始评分（0–4，概率加权期望值）")
print(cell("候选人", 20) + "".join(cell(dim, 18) for dim in DIMS))
for name in RESUMES:
    print(cell(name, 20) + "".join(cell(f"{raw_scores[name][dim]:.2f}", 18) for dim in DIMS))''')
    c.step("### 3.4 定义两套岗位权重\n\n权重来自文档示例：**资深 IC** 40% Python + 10% 管理 + 40% 架构 + 10% 泛用；**工程经理** 15% Python + 40% 管理 + 20% 架构 + 25% 泛用。"
           "`composite()` 先把每维除以最高档 4 归一化到 0–1，再加权求和。",
           '''ROLE_WEIGHTS = {
    "资深 IC": {"python_depth": 0.40, "team_leadership": 0.10, "system_design": 0.40, "generalist": 0.10},
    "工程经理": {"python_depth": 0.15, "team_leadership": 0.40, "system_design": 0.20, "generalist": 0.25},
}
TOP_LEVEL = len(RUBRIC_QUESTIONS["python_depth"].criteria) - 1   # 4


def composite(raw_row, weights):
    """把一行原始评分（0–4）归一化到 0–1 后按权重加权求和。"""
    return sum((raw_row[dim] / TOP_LEVEL) * weight for dim, weight in weights.items())


def ranking(weights):
    return sorted(RESUMES, key=lambda name: composite(raw_scores[name], weights), reverse=True)''')
    c.step("### 3.5 计算综合分并排名：同一批评分喂给两套权重，观察排名是否反转。", '''print(cell("候选人", 20) + "".join(cell(role, 12) for role in ROLE_WEIGHTS))
for name in RESUMES:
    print(cell(name, 20) + "".join(cell(f"{composite(raw_scores[name], w):.3f}", 12) for w in ROLE_WEIGHTS.values()))
print()
for role, weights in ROLE_WEIGHTS.items():
    print(f"『{role}』岗位排名: " + " > ".join(ranking(weights)))''')
    c.step("### 3.6 换个岗位 = 改一行权重\n\n假设现在招「首席架构师」，架构能力权重提到 60%——不用重新评分，直接换权重重排。", '''w_architect = {"python_depth": 0.20, "team_leadership": 0.10, "system_design": 0.60, "generalist": 0.10}
print("『首席架构师』(60% 架构) 排名: " + " > ".join(ranking(w_architect)))
print("重新请求模型的次数：0")''')
    c.md("**观察与理解：** 权重让你清楚地看到综合分是怎么算出来的；排名随权重反转，说明的是**权重决定了谁排前面**，不是哪位候选人更好。"
         "真实运行里的评分以输出为准；如果排名和团队的判断不符，先看各维度的原始分和分布，再决定是改权重还是改量表描述。")

    # ── 4. 意图路由 ───────────────────────────────────────────────
    c.md(f"""## 4. 意图路由（Intent routing）

> 在昂贵/专业的处理器之前放一个快速、廉价的分类器：**确定性代码 → 专家 LLM → 人工**。

并非每个请求都需要同一种处理器，它们的成本与能力完全不同：

| 处理器 | 成本 | 适合 |
|---|---|---|
| 确定性代码（查数据库等） | 几乎为零 | 查询类、流程固定 |
| 专家 LLM（带领域上下文） | 中 | 需要生成回复、有一定判断 |
| 人工客服 | 最高 | 复杂纠纷、情绪升级、模型不确定 |

TypeSafe 作为分类器部署在最前面，用一次廉价的调用来决定“这件事该交给谁”。
路由决策（控制流）完全在你的代码里，模型只负责“这条消息是什么意图、有多复杂”这一个狭窄的语义判断——
把两者分开，系统才既获得语言理解，又不放弃可预测性。""")
    c.step("### 4.1 定义五条测试消息\n\n覆盖五种情况：查订单（确定性）、购前咨询（产品 LLM）、退货（退货 LLM）、愤怒投诉（应升级人工）、乱码（模型应“不敢确定”）。",
           '''SUPPORT_MESSAGES = [
    "我的订单 #12345 到哪了？三天前就显示发货了。",
    "X 型号的意式咖啡机附赠不锈钢拉花缸吗？",
    "那双跑鞋我想退货，偏小半码。",
    "这是第三次坏了，客服一直互相推。我要全额退款，让你们经理给我回电话，不然我就向银行发起拒付了。",
    "。。。",
]''')
    c.step("### 4.2 定义分类问题：两道题一次并行评出\n\n`intent`（Choice）：消息的主要意图，四选一；`complexity`（Score）：解决该请求的复杂程度，三档量表。",
           '''ROUTER_QUESTIONS = {
    "intent": Choice(
        instructions="这条客户消息的主要意图",
        criteria={"order_status": "询问已有订单的状态", "product_question": "购买前咨询产品",
                  "return_exchange": "想退货或换货", "complaint": "对体验不满，希望得到解决"}),
    "complexity": Score(
        instructions="解决该请求的复杂程度",
        criteria=["简单查询或标准流程", "需要一定判断或多步流程", "特殊情况、边缘案例或需要升级处理"]),
}''')
    c.offline_step("离线示例：意图的最大概率和复杂度分布均为演示数值，置信度由公式算出。", '''for text, (intent, p, complexity) in zip(SUPPORT_MESSAGES, [
    ("order_status", 0.96, {0: 1.0, 1: 0.0, 2: 0.0}),
    ("product_question", 0.89, {0: 0.5, 1: 0.5, 2: 0.0}),
    ("return_exchange", 0.91, {1: 0.9, 2: 0.1}),
    ("complaint", 0.90, {1: 0.18, 2: 0.82}),      # 期望分 1.82：高于“多步流程”，应升级
    ("product_question", 0.26, {0: 0.7, 1: 0.3, 2: 0.0}),   # 四个选项几乎均分：置信度接近 0
]):
    others = [k for k in ROUTER_QUESTIONS["intent"].criteria if k != intent]
    share = (1 - p) / len(others)
    OFFLINE[text] = {
        "intent": fake_choice({k: p if k == intent else share for k in ROUTER_QUESTIONS["intent"].criteria}),
        "complexity": fake_score(complexity, ROUTER_QUESTIONS["complexity"].criteria)}''')
    c.step("### 4.3 定义三个处理器\n\n本笔记用打印代替真实后端；成本阶梯是真实的：确定性代码不花钱、专家 LLM 花小钱、人工最贵。",
           '''def deterministic_order_lookup(message):
    """订单查询：直接查数据库，不调用任何模型。"""
    return "[确定性代码] 查订单库"


def specialist_llm(kind, message):
    """带领域上下文的专家 LLM（产品答疑 / 退货流程 / 投诉安抚）。"""
    return f"[{kind} 专家 LLM]"


def human_agent(message):
    """人工客服：最贵，留给复杂与不确定的情况。"""
    return "[人工客服]"''')
    c.step("### 4.4 定义路由函数\n\n两条安全优先的设计：意图置信度 < 0.5 → 不猜，直接人工；投诉类：复杂度 > 1 或复杂度的置信度 < 0.5 → 升级人工。",
           '''def route(message, answers):
    intent, complexity = answers["intent"], answers["complexity"]
    if intent.confidence < 0.5:
        return human_agent(message), "意图置信度不足"
    if intent.choice == "order_status":
        return deterministic_order_lookup(message), "确定性查询"
    if intent.choice == "product_question":
        return specialist_llm("产品", message), "产品咨询"
    if intent.choice == "return_exchange":
        return specialist_llm("退货", message), "标准退货流程"
    if complexity.score > 1 or complexity.confidence < 0.5:
        return human_agent(message), "投诉且复杂，或复杂度本身含糊"
    return specialist_llm("投诉处理", message), "简单投诉"''')
    c.mode_step("### 4.5 运行路由器：每条消息一次调用（intent 与 complexity 两问并行）。",
                '''router_rows = []
for index, message in enumerate(SUPPORT_MESSAGES, 1):
    resp = ts.call(message, ROUTER_QUESTIONS, f"路由·{index}")
    handler, reason = route(message, resp.answers)
    router_rows.append((message, resp.answers, handler, reason))
    shown = message if len(message) <= 24 else message[:24] + "…"
    intent, complexity = resp.answers["intent"], resp.answers["complexity"]
    print(f"「{shown}」 intent={intent.choice}（{intent.confidence:.2f}）complexity={complexity.score:.2f}"
          f"（{complexity.confidence:.2f}）→ {handler}；{reason}")''',
                '''router_rows = []
for index, message in enumerate(SUPPORT_MESSAGES, 1):
    resp = ts.call(message, ROUTER_QUESTIONS, sample_for(OFFLINE, message), f"路由·{index}")
    handler, reason = route(message, resp.answers)
    router_rows.append((message, resp.answers, handler, reason))
    shown = message if len(message) <= 24 else message[:24] + "…"
    intent, complexity = resp.answers["intent"], resp.answers["complexity"]
    print(f"「{shown}」 intent={intent.choice}（{intent.confidence:.2f}）complexity={complexity.score:.2f}"
          f"（{complexity.confidence:.2f}）→ {handler}；{reason}")''')
    c.mode_step("用固定答案把每个处理器和两条安全规则各走一遍（不发请求）。",
                '''def router(intent, p, score=1.0, score_conf=1.0):
    n = len(ROUTER_QUESTIONS["intent"].criteria)
    return {
        "intent": SimpleNamespace(choice=intent, confidence=round((p - 1 / n) / (1 - 1 / n), 4)),
        "complexity": SimpleNamespace(score=score, confidence=score_conf),
    }


for label, answers in [
    ("订单，置信度足", router("order_status", 0.99)),
    ("意图置信度 0.47", router("order_status", 0.47)),
    ("投诉，复杂度 1.0", router("complaint", 0.99, score=1.0, score_conf=1.0)),
    ("投诉，复杂度 1.82", router("complaint", 0.99, score=1.82, score_conf=0.73)),
    ("投诉，复杂度两端各半", router("complaint", 0.99, score=1.0, score_conf=0.0)),   # 期望分 1.0，但置信度为 0
]:
    print(f"{label} → {route('测试', answers)[0]}")''',
                '''def router(intent, p, complexity, levels=None):
    levels = levels or {0: 0.0, 1: 1.0, 2: 0.0}
    others = [k for k in ROUTER_QUESTIONS["intent"].criteria if k != intent]
    share = (1 - p) / len(others)
    return {"intent": fake_choice({k: p if k == intent else share for k in ROUTER_QUESTIONS["intent"].criteria}),
            "complexity": fake_score(levels, ROUTER_QUESTIONS["complexity"].criteria)}


for label, answers in [
    ("订单，置信度足", router("order_status", 0.99, None)),
    ("意图置信度 0.47", router("order_status", 0.47, None)),
    ("投诉，复杂度 1.0", router("complaint", 0.99, None, {1: 1.0})),
    ("投诉，复杂度 1.82", router("complaint", 0.99, None, {1: 0.18, 2: 0.82})),
    ("投诉，复杂度两端各半", router("complaint", 0.99, None, {0: 0.5, 2: 0.5})),   # 期望分 1.0，但置信度为 0
]:
    print(f"{label} → {route('测试', answers)[0]}")''', tags=["fixed-responses"])
    c.md("**观察与理解：** 查订单的消息走确定性代码，这类流量最大的请求完全不花模型的钱；复杂度接近“需升级”的投诉被抬到人工；"
         "乱码被低置信度兜底到人工。最后一行是 Score 的特点：期望分 1.0 看着像“多步流程”，但概率集中在两端、置信度为 0，所以同样升级人工。"
         "本次运行里五条消息各走了哪里，看上面的输出。")

    c.finish(
        "| 模式 | 实验验证的行为 | 代码里的关键点 |\n|---|---|---|\n"
        "| 推测性扇出 | 5 个问题一次请求并行返回；投机答案按分支取用；逐条比批量多花 token | 事后按分支读 `answers` |\n"
        "| 置信度门控路由 | 同一个意图答案，按置信度走多条路径 | 阈值跟操作风险走；other 不自动执行 |\n"
        "| 复合评分 | 4 个原子评分 → 代码权重 → 岗位不同排名不同 | `score` 先归一化再加权；改权重不重新请求 |\n"
        "| 意图路由 | 分类器在处理器之前，便宜的先上 | 低置信度、复杂或含糊的投诉兜底人工 |\n\n"
        f"延伸阅读：官方 [Patterns]({DOC}/patterns) · [推测性扇出]({DOC}/patterns/fan-out) · "
        f"[按置信度路由]({DOC}/patterns/confidence-routing) · [复合评分]({DOC}/patterns/composite-scoring) · [意图路由]({DOC}/patterns/intent-routing)；"
        f"概念回顾见 {notebook_link('primitives', '原语')} 与 {notebook_link('confidence', '置信度')}；"
        f"把模式用到真实数据见[实战指南](../04_实战指南/README.md)。",
        "为你们的工单系统设计一个路由器。(1) 哪些问题可以放进同一次请求？(2) 哪条规则必须留在代码里、不交给模型？"
        "(3) 如果「请用户确认」这一档连续一个月一次都没出现，应该删掉它吗？",
        "(1) 只要某个问题的答案不需要另一个问题的答案来构造，就放进同一次请求。(2) 权限、金额上限、不可逆操作的条件留在代码里。"
        "(3) 不删：它是为模型行为分布变化预留的安全网；可以用固定答案定期检查这条路径，并记录它没有出现。",
    )
    return c.save()


if __name__ == "__main__":
    print(build())
