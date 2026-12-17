"""生成原语章：同一条中文 state 的三种切法、Choice 扇出、Score 量表与加权、Noul 阈值、结构化输入。

正文里的数字分三类并分别标明：官方文档公布的示例值（离线示例按它拟制）、本次运行的实际输出、
以及由输出当场算出的对比。不把某一次运行的概率写进正文当结论。
"""
from notebook_support import Chapter, notebook_link, sources

DOC = "https://docs.typesafe.ai"


def build(variant="online"):
    c = Chapter("primitives", "TypeSafe 原语实验（Primitives Lab）", "primitives",
                "用同一条中文 state 体验 Choice / Score / Noul 三种答案形状，读懂概率、置信度和期望分，"
                "再把复杂判断拆成多个 Score 在代码里加权。",
                "| 📖 理论速览 | 三种原语、问题的解剖、一秒判断、一次多问 |\n"
                "| 1 | 原语概览：同一 state 三种切法 |\n"
                "| 2 | Choice：单题路由、五问批量、投机问题、批量与逐条的 token |\n"
                "| 3 | Score：量表、同一分数的不同分布、归一化加权 |\n"
                "| 4 | Noul：阈值三路分流、Noul 对 Score |\n"
                "| 5 | 进阶：结构化 instructions 与 criteria |", calls=27, variant=variant)
    c.prepare()
    c.mode_code(
        '''SEVERITY_LEVELS = [
    "外观问题；不影响功能",
    "功能受损或降级；存在变通方案",
    "阻塞性问题；没有任何变通方案",
]''',
        '''# 各节的输入在各自的章节里定义；离线示例紧跟在输入后面，以输入的原文为键，改了输入就取不到。
OFFLINE = {}

SEVERITY_LEVELS = [
    "外观问题；不影响功能",
    "功能受损或降级；存在变通方案",
    "阻塞性问题；没有任何变通方案",
]''',
    )

    # ── 理论速览 ─────────────────────────────────────────────────
    c.md(f"""## 📖 理论速览：读懂实验需要的核心概念

以下内容提炼自官方文档的概念章节（[System One]({DOC}/concepts/system-one) ·
[状态]({DOC}/concepts/state) · [原语]({DOC}/primitives)），中文版见镜像站对应页面。

### 三种原语对照表

原语是 System One 的小型、类型化构建块。**一个问题**定义了要对某个状态做出的一项判断，
**一个答案**就是返回的那个类型化值。

| 类型 | 它回答什么 | 返回字段 | 何时用 |
|---|---|---|---|
| [Choice]({DOC}/primitives/choice) | 这些选项中的哪一个？ | `choice`, `probabilities`, `confidence` | 答案落在已知、无序的选项集合 |
| [Score]({DOC}/primitives/score) | 落在量表的哪一级？ | `score`, `legend`, `probabilities`, `confidence` | 答案落在一个能用级别描述的连续谱上 |
| [Noul]({DOC}/primitives/noul) | 这是否为真？ | `noul`（0–1，“是”的概率本身） | 干净的「是/否」判断 |

> 🔎 **关键差异**：Noul 没有单独的 `confidence` 字段——它的分布只有「是」「否」两端，
> 单个 `noul` 值已经完整描述了不确定性。Choice/Score 把概率分散在多个选项/级别上，
> `confidence` 才是对这种「分散程度」的概括。公式见[置信度]({DOC}/confidence)页和本仓库的
> {notebook_link('confidence', '置信度')} 一章。

### 一个问题的解剖

每个问题都有 **`ID`** + **`type`** + **`instructions`**（Choice/Score 另有 **`criteria`**）：

- **ID**：你自己选的键，例如 `refund_requested`。**模型看不到 ID**，ID 只在响应里标识答案；
- **type**：`choice` / `score` / `noul` 之一；
- **instructions**：你向模型提出的完整问题——即便 ID 看起来不言自明，instructions 也必须把问题写完整；
- **criteria**：Choice 是选项映射（`{{key: 描述}}`），Score 是有序级别数组（2 到 10 级），Noul 是可选的 `{{true: 描述, false: 描述}}`。

### 「一秒判断」原则

System One 是为快速、聚焦的判断而构建的。**只要求那些懂行的人在拿到正确上下文后一秒钟内
就能做出的判断**——

- 「这条消息是否传达了紧迫感？」→ ✅ 好问题；
- 「分析这条消息并确定最佳行动方案」→ ❌ 需要慢推理，正是要拆成小问题、再在代码中组合答案的信号。

> 如果一个判断依赖多个独立因素，就分别就每个因素提问，用你自己的逻辑组合答案——
> 与其问「给这个创业路演打分」，不如分别询问市场规模、技术可行性和差异化程度，
> 然后在代码里按相对重要性加权。

### 一次请求多个问题

**所有问题看到的是同一个 state，被独立评估，答案按 ID 返回**。增加问题几乎不改变响应时间，
只多消耗额外问题的 token，而这些非常便宜。2.4 节会当场比较一次批量请求和五次单独请求的 token。
某个问题的答案要等另一个问题的答案才能构造时（例如按上一层的结果决定下一层的选项），才需要第二次请求。

### 三种软件架构

| 架构 | 控制流由谁掌控 | 原语所在位置 |
|---|---|---|
| 传统软件 | 代码 | — |
| LLM 智能体 | 模型自身 | — |
| **AI 驱动的软件** | **代码** | **System One 原语插入到代码的判断点** |

原语存在的全部意义，就是让「代码 + 模型」的混合系统里**代码始终掌控制流**——
模型只回答狭窄、结构化的判断，组合与执行由代码完成。""")

    # ── 1. 原语概览 ───────────────────────────────────────────────
    c.md("""## 1. 原语概览：同一条 state，三种切法

把同一段中文支持工单分别用三种原语提问，直观看到三种答案形状的差异。
**Choice** 给一个选项 + 完整概率分布；**Score** 给一个数字（概率加权期望值）+ 各级概率；
**Noul** 就是一个「是」的浮点数。

**为什么 Choice/Score 需要 `confidence`、Noul 不需要？**

| 类型 | 概率分布形状 | confidence 含义 |
|---|---|---|
| Choice（4 个选项） | 4 个数加起来 = 1 | 最大概率比“均分”高出多少 |
| Score（3 个级别） | 3 个数加起来 = 1 | 概率离最可能的级别有多集中 |
| Noul（2 个端点） | 1 个数（「是」的概率）本身就是分布 | 不需要额外的 confidence 字段 |

Choice 的公式只看最大概率，Score 的公式还会看概率离峰值有多远，两者不同；细节在置信度一章展开。""")
    c.step("### 1.1 定义 state（一条故意写得很“杂”的支持工单）", '''SUPPORT_TICKET = (
    "你好，我上周下的订单（编号 98423）被扣了两次钱。"
    "更新之后账号一直登录不上，希望能尽快加一个 Apple Pay 的支持。"
    "说真的，这种体验挺让人生气的。"
)''')
    c.step("### 1.2 定义三个问题：同一 state 三种切法\n\n"
           "| 问题 ID | 类型 | 它回答什么 |\n|---|---|---|\n"
           "| `category` | Choice | 大类（缺陷/账单/需求/账号） |\n"
           "| `severity` | Score | 严重程度（三级量表） |\n"
           "| `refund_requested` | Noul | 是否明确要求退款 |",
           '''SHAPE_QUESTIONS = {
    "category": Choice(
        instructions="判断这条支持工单的大类",
        criteria={
            "bug_report": "用户报告产品损坏或出现错误",
            "billing": "扣款、发票、退款、订阅",
            "feature_request": "用户请求新功能",
            "account": "登录、权限、个人资料、安全",
        },
    ),
    "severity": Score(instructions="所报告问题的严重程度", criteria=SEVERITY_LEVELS),
    "refund_requested": Noul(instructions="用户明确要求退款或补偿"),
}''')
    c.offline_step("离线示例：Choice 的标签是概率最大的选项，置信度由同一个分布算出。", '''OFFLINE[SUPPORT_TICKET] = {
    "category": fake_choice({"billing": 0.71, "account": 0.11, "bug_report": 0.18, "feature_request": 0.0}),
    "severity": fake_score({0: 0.0, 1: 0.79, 2: 0.21}, SEVERITY_LEVELS),
    "refund_requested": fake_noul(0.31),
}''')
    c.mode_step("### 1.3 一次调用，三种答案",
                '''shape_resp = ts.call(SUPPORT_TICKET, SHAPE_QUESTIONS, "三种切法")
print("模型:", shape_resp.model, "| 计费 input_tokens:", shape_resp.usage.input_tokens)''',
                '''shape_resp = ts.call(SUPPORT_TICKET, SHAPE_QUESTIONS, sample_for(OFFLINE, SUPPORT_TICKET), "三种切法")
print("模型:", shape_resp.model, "| 计费 input_tokens:", shape_resp.usage.input_tokens)''')
    c.code('''for name, a in shape_resp.answers.items():
    if a.type == "choice":
        print(f"  {name:18} (Choice)  choice={a.choice!r}  conf={a.confidence:.2f}")
        print(f"  {'':18}           probs={a.probabilities}")
    elif a.type == "score":
        print(f"  {name:18} (Score)   score={a.score:.2f}    （概率加权期望值，可为小数）  conf={a.confidence:.2f}")
        print(f"  {'':18}           probs={a.probabilities}")
    else:
        print(f"  {name:18} (Noul)    noul={a.noul:.2f}    （没有 confidence 字段）")''')
    c.md("""**观察与理解：**

- **Choice** 有三个值：`choice`（概率最大的选项）+ `probabilities`（全部选项的分布）+ `confidence`；
- **Score** 多一个 `legend`（级别编号→描述），把分数解读回人类语言；
- **Noul** 只有 `noul`，**没有 confidence**——单个数已经完整描述了「是/否」两端的不确定性。

三个问题共享同一次请求里的 state，但各自独立作答：`category` 偏向账单，并不迫使 `severity` 或 `refund_requested` 跟着变。""")
    c.step("核对答案内部的三个关系（对本次输出成立才说明读法正确）：Choice 的标签是概率最大的选项，Score 的分数等于分布的期望，Choice 的置信度等于 `(n × p_max − 1) / (n − 1)`。",
           '''def check_relations(response, label):
    for name, answer in response.answers.items():
        if answer.type == "noul":
            continue
        p = answer.probabilities
        if answer.type == "choice":
            top = max(p, key=p.get)
            n = len(p)
            print(f"{label} {name}: 标签是最大项={answer.choice == top}，"
                  f"置信度符合公式={math.isclose(answer.confidence, (n * p[top] - 1) / (n - 1), abs_tol=0.01)}")
        elif answer.type == "score":
            expected = sum(level * w for level, w in p.items())
            print(f"{label} {name}: 分数等于期望={math.isclose(answer.score, expected, abs_tol=0.01)}")


check_relations(shape_resp, "三种切法")''')

    # ── 2. Choice ─────────────────────────────────────────────────
    c.md("""## 2. Choice（选择）：单题路由与五问批量

当答案落在已知、无序的选项集合里时用 Choice。本节先用一条简单工单做单题路由，
然后用官方文档的「五问批量」范例做一个完整的工单分诊——其中四个问题是「投机」问题，
代码只取当前分支需要的字段。

**几个文档强调的最佳实践**：

- **完整列表**：把团队、类别、产品的**完整列表**交给模型，而不是一份入围名单——一个 Choice 最多 255 个选项；
- **`other` / `none of the above`**：当列表可能覆盖不到所有输入时，加上这两个选项之一，让模型表示「都不合适」；
- **`null` 描述**：当选项名称本身已经清晰（如 `calm` / `frustrated` / `angry`），描述字段传 `None` 即可；
- **推测性问题**：有些问题只有在前一个问题的答案是特定值时才有意义（典型如 `return_reason` 只有在
  `department == returns` 时才有用）。文档明确允许：照常发，代码忽略不相关的答案即可。""")
    c.mode_step("### 2.1 单 Choice：把一条工单路由到部门",
                '''SIMPLE_TICKET = "我的跑鞋寄错尺码了。能帮我换一双 10 码的吗？"
DEPARTMENTS = {
    "returns": "换货、退货、错发或损坏",
    "shipping": "配送状态、延误、丢件",
    "billing": "扣款、发票、付款问题",
}
DEPARTMENT_Q = {"department": Choice(instructions="由哪个团队处理这条工单", criteria=DEPARTMENTS)}

simple_resp = ts.call(SIMPLE_TICKET, DEPARTMENT_Q, "单题路由")
ans = simple_resp.answers["department"]
print(f"  choice = {ans.choice!r}  conf = {ans.confidence:.2f}  probs = {ans.probabilities}")''',
                '''SIMPLE_TICKET = "我的跑鞋寄错尺码了。能帮我换一双 10 码的吗？"
DEPARTMENTS = {
    "returns": "换货、退货、错发或损坏",
    "shipping": "配送状态、延误、丢件",
    "billing": "扣款、发票、付款问题",
}
DEPARTMENT_Q = {"department": Choice(instructions="由哪个团队处理这条工单", criteria=DEPARTMENTS)}

OFFLINE[SIMPLE_TICKET] = {"department": fake_choice({"returns": 1.0, "shipping": 0.0, "billing": 0.0})}

simple_resp = ts.call(SIMPLE_TICKET, DEPARTMENT_Q, sample_for(OFFLINE, SIMPLE_TICKET), "单题路由")
ans = simple_resp.answers["department"]
print(f"  choice = {ans.choice!r}  conf = {ans.confidence:.2f}  probs = {ans.probabilities}")''')
    c.step("### 2.2 五问批量：官方文档的「复杂工单」范例（中文重述）\n\n"
           "这是一条**故意写得很杂**的工单：晚到 + 错码 + 重复扣款 + 客户没说要怎么处理。"
           "5 个问题里只有 1 个（`department`）是当前必须，其余 4 个都是「投机」问题。",
           '''COMPLEX_TICKET = (
    "鞋子晚了两周才到，而且尺码不对。"
    "更糟的是我信用卡上看到两笔 120 美元的扣款。"
    "你们到底打算怎么处理？"
)
TRIAGE_QUESTIONS = {
    "department": Choice(instructions="由哪个团队处理这条工单", criteria=DEPARTMENTS),
    "return_reason": Choice(instructions="如果要退货，原因是什么", criteria={
        "wrong_size": "尺码不合适", "wrong_item": "送错了商品", "damaged": "破损或故障",
        "changed_mind": "商品没问题但客户不想要了", "other": "其他原因"}),
    "shipping_issue": Choice(instructions="如果是配送问题，是哪一种", criteria={
        "not_delivered": "包裹从未送达", "delayed": "延误但还在路上", "wrong_address": "送错地址",
        "damaged_in_transit": "运输途中损坏", "other": "其他"}),
    "requested_resolution": Choice(instructions="客户希望怎么处理", criteria={
        "exchange": "换货", "refund": "退款", "replacement": "补发同一商品", "information": "只是问询"}),
    "tone": Choice(instructions="客户语气如何", criteria={"calm": None, "frustrated": None, "angry": None}),
}''')
    c.offline_step("离线示例取官方文档为这条工单公布的分布（英文原文上的结果）。", '''OFFLINE[COMPLEX_TICKET] = {
    "department": fake_choice({"returns": 0.61, "shipping": 0.04, "billing": 0.35}),
    "return_reason": fake_choice({"wrong_size": 1.0, "wrong_item": 0.0, "damaged": 0.0,
                                  "changed_mind": 0.0, "other": 0.0}),
    "shipping_issue": fake_choice({"delayed": 0.74, "other": 0.26, "not_delivered": 0.0,
                                   "wrong_address": 0.0, "damaged_in_transit": 0.0}),
    "requested_resolution": fake_choice({"refund": 0.40, "replacement": 0.34, "exchange": 0.24,
                                         "information": 0.02}),
    "tone": fake_choice({"frustrated": 0.84, "angry": 0.16, "calm": 0.0}),
}''')
    c.mode_step("发起一次带 5 个问题的请求，并记下它的输入 token，2.4 节要和逐条调用比较。",
                '''triage_resp = ts.call(COMPLEX_TICKET, TRIAGE_QUESTIONS, "五问批量")
batch_tokens = triage_resp.usage.input_tokens
print("模型:", triage_resp.model, "| 计费 input_tokens:", batch_tokens)
for name, a in triage_resp.answers.items():
    print(f"  {name:22} choice={a.choice!r:<16} conf={a.confidence:.2f}  {a.probabilities}")''',
                '''triage_resp = ts.call(COMPLEX_TICKET, TRIAGE_QUESTIONS, sample_for(OFFLINE, COMPLEX_TICKET), "五问批量")
batch_tokens = triage_resp.usage.input_tokens
print("模型:", triage_resp.model, "| 计费 input_tokens:", batch_tokens)
for name, a in triage_resp.answers.items():
    print(f"  {name:22} choice={a.choice!r:<16} conf={a.confidence:.2f}  {a.probabilities}")''')
    c.step("### 2.3 代码只取当前分支需要的字段（投机兑现）\n\n"
           "按官方示例的分诊逻辑：部门不确定时交人工；分派给概率最大的团队；另一个团队也占到一定概率时给它一份副本；"
           "客户没说想怎么处理时先问，不猜。",
           '''MANUAL_TRIAGE_BELOW = 0.3    # 部门置信度低于它：交人工分诊
COPY_TEAM_ABOVE = 0.25       # 其他部门的概率高于它：给它一份副本
ASK_BELOW = 0.5              # 处理意愿的置信度低于它：先问客户


def triage(response):
    department = response.answers["department"]
    if department.confidence < MANUAL_TRIAGE_BELOW:
        return {"team": None, "action": "人工分诊"}
    issue = {"returns": "return_reason", "shipping": "shipping_issue"}.get(department.choice)
    decision = {"team": department.choice}
    if issue:
        decision["issue"] = response.answers[issue].choice
    copies = [t for t, p in department.probabilities.items() if t != department.choice and p > COPY_TEAM_ABOVE]
    if copies:
        decision["copy"] = copies
    resolution = response.answers["requested_resolution"]
    if resolution.confidence < ASK_BELOW:
        decision["resolution"] = "先问客户想怎么处理"
    elif resolution.choice == "refund":
        decision["resolution"] = "进入退款审批"
    else:
        decision["resolution"] = resolution.choice
    if response.answers["tone"].choice == "angry":
        decision["flag"] = "资深坐席"
    return decision''')
    c.step("把分诊逻辑用到刚才的批量答案上。", '''print(json.dumps(triage(triage_resp), ensure_ascii=False))''')
    c.md("离线示例里：部门是 `returns`（0.61），`billing` 也占到 0.35，所以账单组会收到一份副本；`shipping_issue` 的答案根本没被读取；"
         "客户想要什么只有 0.40 的概率（置信度 0.20），所以先问不猜。真实运行时这三个判断落在哪一侧，以实际输出为准。")
    c.mode_step("### 2.4 批量与逐条：同样的五个问题，分五次单独请求\n\n每个单独的请求都要再带一遍完整的 state。逐条的答案和批量是否一致、token 多了多少，都从输出里读。",
                '''single_responses = {
    name: ts.call(COMPLEX_TICKET, {name: question}, "逐条·" + name)
    for name, question in TRIAGE_QUESTIONS.items()
}
single_total = sum(r.usage.input_tokens for r in single_responses.values())
same = [name for name in TRIAGE_QUESTIONS
        if single_responses[name].answers[name].choice == triage_resp.answers[name].choice]
print(f"五个问题里，逐条与批量的标签一致的有 {len(same)} 个")
print(f"批量一次 {batch_tokens} 个输入 token；逐条五次合计 {single_total} 个，是批量的 {single_total / batch_tokens:.2f} 倍")''',
                '''single_responses = {
    name: ts.call(COMPLEX_TICKET, {name: question}, {name: sample_for(OFFLINE, COMPLEX_TICKET)[name]}, "逐条·" + name)
    for name, question in TRIAGE_QUESTIONS.items()
}
single_total = sum(r.usage.input_tokens for r in single_responses.values())
same = [name for name in TRIAGE_QUESTIONS
        if single_responses[name].answers[name].choice == triage_resp.answers[name].choice]
print(f"五个问题里，逐条与批量的标签一致的有 {len(same)} 个")
print("离线示例没有 token 计量（记为 0 表示未测量），不做比较。")''')
    c.md("""**观察与理解：** 逐条的 token 更多，因为 `state` 随每次请求重复发送；节省的比例取决于 state 相对问题有多大。
官方的[并行问题实战指南](https://docs.typesafe.ai/cookbooks/parallel_questions)用一份约 54,000 字符的 GDPR 词条、13 个问题测得合并调用便宜 12.2 倍、快 10 倍
（`jev-1.12`，2026-09，5 次运行取平均，逐条的耗时按串行相加）。那是文档主导的长输入；本节这条短工单的倍数要小得多，以本次输出为准，不能套用 12.2 倍。""")

    # ── 3. Score ──────────────────────────────────────────────────
    c.md(f"""## 3. Score（评分）：量表、期望分、归一化加权

当答案落在一个**连续谱**上、且你能描述谱上每个点含义时用 Score。
本节做三件事：(a) 五条 bug 报告的严重度曲线；(b) 同一个分数背后的不同分布；(c) 把一个宽泛判断拆成三个 Score 并归一化加权。

**`score` 是概率加权期望值**。官方文档的算例：

```text
probabilities = {{0: 0.0, 1: 0.57, 2: 0.43}}
score = 0×0.0 + 1×0.57 + 2×0.43 = 1.43
```

**两个关键性质**：

1. **小数分数有意义**——1.43 表示「在级别 1 和级别 2 之间，偏向级别 1」；
   它**不是**「有 43% 的客户没有变通办法」；
2. **不同的分布可能产生相同的分数**：分数 1.0 既可能是「全部概率都在级别 1」，也可能「一半在 0、一半在 2」。
   解读分数必须**结合 `probabilities` 和 `confidence`**。

**写好级别**：描述**情境**而不是**程度**——「功能受损但存在变通方案」是有用的；
「中等严重」是无用的（没有可以匹配的具体内容）。每个级别独立判断，模型看不到级别编号，所以“比上一级更严重”这类写法没有作用。
级别数在 2 到 10 之间，三个往往就够。同一量表的两种措辞在你的数据上可能表现差异很大，
官方建议**用你自己的数据测试修改后的描述**，并且更高的置信度并不说明某个描述更好。
详见 [Score]({DOC}/primitives/score)。""")
    c.step("### 3.1 定义问题：bug 严重度（三级量表）", '''SEVERITY_QUESTIONS = {"bug_severity": Score(
    instructions="所报告问题的严重程度", criteria=SEVERITY_LEVELS)}''')
    c.step("### 3.2 准备 5 条不同强度的 bug 报告\n\n它们是官方 Score 页五条英文报告的中文译文。",
           '''BUG_REPORTS = [
    "设置页面上导出按钮的位置偏差了几个像素。",
    "PDF 导出按钮点击后没有任何反应。我仍然可以导出 CSV 然后自己转换，但这太花时间了。",
    "导出为 PDF 失败，转圈图标永远转不完。我们团队有些人说 CSV 导出对他们仍然有效，另一些人说也失败了。",
    "导出按钮会让 Safari 中的设置页面崩溃。在 Chrome 中正常，但我们有少数客户只用 Safari。",
    "从今天早上开始，我们团队没有人能登录。每次尝试都会收到 500 错误。",
]''')
    c.mode_step("记下官方 Score 页为这五条报告的英文原文公布的值，留着和本次输出并排比较。",
                '''DOC_PUBLISHED = {  # 官方 Score 页公布的值（英文原文，jev-1.13.0）
    "score": [0.0, 1.0, 1.11, 1.43, 2.0],
    "confidence": [1.0, 1.0, 0.84, 0.35, 1.0],
}''',
                '''DOC_PUBLISHED = {  # 官方 Score 页公布的值（英文原文，jev-1.13.0）
    "score": [0.0, 1.0, 1.11, 1.43, 2.0],
    "confidence": [1.0, 1.0, 0.84, 0.35, 1.0],
    "probabilities": [{0: 1.0, 1: 0.0, 2: 0.0}, {0: 0.0, 1: 1.0, 2: 0.0}, {0: 0.0, 1: 0.89, 2: 0.11},
                      {0: 0.0, 1: 0.57, 2: 0.43}, {0: 0.0, 1: 0.0, 2: 1.0}],
}
for report, probabilities in zip(BUG_REPORTS, DOC_PUBLISHED["probabilities"]):
    OFFLINE[report] = {"bug_severity": fake_score(probabilities, SEVERITY_LEVELS)}''')
    c.mode_step("### 3.3 对每条报告发起调用",
                '''severity = [
    ts.call(report, SEVERITY_QUESTIONS, f"严重度·{index}").answers["bug_severity"]
    for index, report in enumerate(BUG_REPORTS)
]
for index, answer in enumerate(severity):
    print(f"  [{index}] score={answer.score:.2f}  conf={answer.confidence:.2f}  probs={answer.probabilities}")''',
                '''severity = [
    ts.call(report, SEVERITY_QUESTIONS, sample_for(OFFLINE, report), f"严重度·{index}").answers["bug_severity"]
    for index, report in enumerate(BUG_REPORTS)
]
for index, answer in enumerate(severity):
    print(f"  [{index}] score={answer.score:.2f}  conf={answer.confidence:.2f}  probs={answer.probabilities}")''')
    c.step("### 3.4 并排比较：本次输出与官方公布值", '''print(f"  {'#':<2} {'本次 score':>10} {'本次 conf':>9} {'官方 score':>10} {'官方 conf':>9}  报告")
for index, (answer, report) in enumerate(zip(severity, BUG_REPORTS)):
    print(f"  {index:<2} {answer.score:>10.2f} {answer.confidence:>9.2f} "
          f"{DOC_PUBLISHED['score'][index]:>10.2f} {DOC_PUBLISHED['confidence'][index]:>9.2f}  {report[:24]}…")''',
           "官方那一列是英文原文上的结果；中文译文上的真实分数以本次输出为准。离线示例与官方数值一致，是因为示例按官方值预先构造。")
    c.md("""**观察与理解：** 第 4 条（只有少数客户用 Safari）在官方公布值里分数落在 1 和 2 之间、置信度最低——
**「在两个级别之间摇摆」是低置信度最常见的原因**。代码里看到置信度很低的分数，应该把它转给人工判断，而不是直接四舍五入到某一档。
哪一条在本次运行里最低，看上面的表。第 3 条的置信度按公式复算是 0.83、官方公布 0.84：公布值只保留两位小数，用它反推的分布再算一遍差 0.01，是舍入造成的。""")
    c.mode_step("同一个分数可以来自不同的分布：两份人工分布的期望分都是 1.0，置信度却不同（不发请求）。",
                '''def score_summary(probs):
    levels = sorted(probs)
    peak = max(levels, key=probs.get)
    spread = sum(p * abs(level - peak) for level, p in probs.items())
    even = sum(abs(level - (len(levels) - 1) / 2) for level in levels) / len(levels)
    return sum(level * p for level, p in probs.items()), max(0.0, 1 - spread / even)


for name, probs in [("两端各一半", {0: 0.5, 1: 0.0, 2: 0.5}), ("全部在级别 1", {0: 0.0, 1: 1.0, 2: 0.0})]:
    score, conf = score_summary(probs)
    print(f"{name}: score={score:.2f}  confidence={conf:.2f}  probs={probs}")
print("只看 score，两种情况无法区分；confidence 和 probabilities 能区分。")''',
                '''split_ends = fake_score({0: 0.5, 1: 0.0, 2: 0.5}, SEVERITY_LEVELS)     # 两端各一半
sure_middle = fake_score({0: 0.0, 1: 1.0, 2: 0.0}, SEVERITY_LEVELS)   # 全部在中间
for name, answer in [("两端各一半", split_ends), ("全部在级别 1", sure_middle)]:
    print(f"{name}: score={answer.score:.2f}  confidence={answer.confidence:.2f}  probs={answer.probabilities}")
print("只看 score，两种情况无法区分；confidence 和 probabilities 能区分。")''', tags=["fixed-responses"])
    c.step("### 3.5 把宽泛判断拆成三个 Score 并归一化加权\n\n"
           "官方「[组合评分](https://docs.typesafe.ai/patterns/composite-scoring)」模式：把宽泛判断拆成多个独立 Score，"
           "在代码里按权重组合。**先归一化**——三级量表返回 0–2，四级量表返回 0–3，"
           "直接加权会让「三级量表的 2 分」和「四级量表的 2 分」量纲错配。"
           "**每个分数除以「最高级别编号」（即 `len(criteria) - 1`）归一到 0–1，权重才有其字面含义。**",
           '''PRIORITY_QUESTIONS = {
    "severity": Score(instructions="所报告问题的严重程度", criteria=SEVERITY_LEVELS),
    "frustration": Score(instructions="用户表现出的挫败程度", criteria=[
        "平静、就事论事", "有些沮丧但仍然礼貌", "非常愤怒，使用强语言或威胁离开"]),
    "report_quality": Score(instructions="用户提供的复现信息对工程师有多大帮助", criteria=[
        "没细节，只说有问题", "提到了功能但没有步骤或环境",
        "有复现步骤或环境，但只有其一", "复现步骤和环境都有"]),
}

SPINNER_TICKET = (
    "导出为 PDF 失败，转圈图标永远转不完。"
    "我们团队有些人说 CSV 导出对他们仍然有效，另一些人说也失败了。"
    "这是我第三次写信了，老实说我受够了。"
    "复现步骤：随便打开一个报表，点导出，选 PDF。Chrome 128 / macOS。"
)''')
    c.mode_step("一次请求拿到三个维度的评分，并核对分数与期望的关系。",
                '''pri_resp = ts.call(SPINNER_TICKET, PRIORITY_QUESTIONS, "三维评分")
check_relations(pri_resp, "三维评分")''',
                '''OFFLINE[SPINNER_TICKET] = {
    "severity": fake_score({0: 0.0, 1: 0.76, 2: 0.24}, PRIORITY_QUESTIONS["severity"].criteria),
    "frustration": fake_score({0: 0.0, 1: 0.72, 2: 0.28}, PRIORITY_QUESTIONS["frustration"].criteria),
    "report_quality": fake_score({0: 0.0, 1: 0.0, 2: 0.0, 3: 1.0}, PRIORITY_QUESTIONS["report_quality"].criteria),
}
pri_resp = ts.call(SPINNER_TICKET, PRIORITY_QUESTIONS, sample_for(OFFLINE, SPINNER_TICKET), "三维评分")
check_relations(pri_resp, "三维评分")''')
    c.step("定义归一化与加权函数，再计算优先级。", '''def normalized(answers, question_id):
    """把 score 除以其最高级别编号，归一到 0–1。"""
    top_level = len(PRIORITY_QUESTIONS[question_id].criteria) - 1
    return answers[question_id].score / top_level


WEIGHTS = {"severity": 0.6, "frustration": 0.3, "report_quality": 0.1}   # 权重在你的代码里
assert math.isclose(sum(WEIGHTS.values()), 1.0)

parts = {key: WEIGHTS[key] * normalized(pri_resp.answers, key) for key in WEIGHTS}
for key, part in parts.items():
    print(f"  {key:15} score={pri_resp.answers[key].score:.2f}  归一化={normalized(pri_resp.answers, key):.3f}"
          f"  × {WEIGHTS[key]} = {part:.3f}")
print(f"\\n  优先级 = {sum(parts.values()):.3f}")''')
    c.md("""**观察与理解：**

- **归一化前的分数不可直接相加**：severity 来自 3 级量表（满档 2），report_quality 来自 4 级量表（满档 3），
  不归一化直接相加会让 report_quality 的影响被放大；
- **报告质量即便拿到满分（3/3），在优先级里也只占 0.1**——是「轻微加成」而不是「决定项」；
- 权重在**你的代码**里——下次产品改主意，把 `WEIGHTS["severity"]` 改成 0.5 即可，不用动提示词，也不用重新请求。

官方页面用同一组分布算出的优先级是 0.664（0.6 × 0.62 + 0.3 × 0.64 + 0.1 × 1.0，分数先四舍五入到两位）；本次运行的值见上表。""")

    # ── 4. Noul ───────────────────────────────────────────────────
    c.md(f"""## 4. Noul（是非判断）：阈值决策、Noul 对 Score

Noul 是干净的「是/否」问题，答案就是「是」的浮点概率。
本节：(a) 复刻官方文档六条客户消息的升级判断；(b) 同一组候选人用 Noul 和 Score 提问的对比；(c) 阈值与三路分流。

**Noul 的特殊性质**：

- **没有 confidence 字段**——单个 `noul` 值已经完整描述「是/否」两端的不确定性；
- **「Noul 的值不是程度的量表」**——它衡量「**命题为真**的概率，不是「**程度**」本身。
  「Python 强吗？」noul=0.5 既可能「经验中等」，也可能「情况不明」。如果你想测程度，用 [Score]({DOC}/primitives/score) 配明确的级别；
- **每个 Noul 只问一个是/否问题**。「客户是否既生气又在要求退款？」把两件事缠在一起，值的意义会减弱，应拆成两个。

**阈值设计**：文档的示例代码用双阈值三路分流：

| 条件 | 动作 | 理由 |
|---|---|---|
| noul < 0.2 | 明确「否」 | 走机器人路径 |
| 0.2 ≤ noul ≤ 0.8 | 中间值 | **不要猜**，交给人工审核 |
| noul > 0.8 | 明确「是」 | 走高置信路径 |

阈值放在哪里取决于出错的代价：两边同样好处理时用 0.5；误判为「是」代价高时调高；漏掉真正的「是」代价高时调低。""")
    c.step("### 4.1 定义问题：客户是否在请求人工坐席", '''ESCALATION_Q = {"is_human_escalation": Noul(instructions="客户是否在请求人工坐席")}''')
    c.mode_step("### 4.2 六条客户消息\n\n消息是官方 Noul 页六条英文消息的中文译文，注释里的数字是官方为英文原文公布的 noul 值。",
                '''ESCALATION_MESSAGES = [
    "谢谢，问题解决了！",                 # 官方公布 0.02
    "怎么重置密码？",                     # 官方公布 0.07
    "我今天就必须解决这件事，不惜一切代价。",  # 官方公布 0.26
    "你是机器人吗？",                     # 官方公布 0.40
    "有没有办法让我找个人谈谈我的发票？",     # 官方公布 0.84
    "我已经问过三次了，能不能让我跟真人谈谈？",  # 官方公布 0.99
]
DOC_PUBLISHED_NOUL = [0.02, 0.07, 0.26, 0.40, 0.84, 0.99]''',
                '''ESCALATION_MESSAGES = [
    "谢谢，问题解决了！",                 # 官方公布 0.02
    "怎么重置密码？",                     # 官方公布 0.07
    "我今天就必须解决这件事，不惜一切代价。",  # 官方公布 0.26
    "你是机器人吗？",                     # 官方公布 0.40
    "有没有办法让我找个人谈谈我的发票？",     # 官方公布 0.84
    "我已经问过三次了，能不能让我跟真人谈谈？",  # 官方公布 0.99
]
DOC_PUBLISHED_NOUL = [0.02, 0.07, 0.26, 0.40, 0.84, 0.99]
for message, probability in zip(ESCALATION_MESSAGES, DOC_PUBLISHED_NOUL):
    OFFLINE[message] = {"is_human_escalation": fake_noul(probability)}''')
    c.mode_step("逐条调用（每条消息是一个独立的 state，不能合并），并和官方公布值并排。",
                '''escalation = []
for index, message in enumerate(ESCALATION_MESSAGES):
    answer = ts.call(message, ESCALATION_Q, f"升级人工·{index}").answers["is_human_escalation"]
    escalation.append(answer.noul)
    print(f"  {answer.noul:.2f}（官方公布 {DOC_PUBLISHED_NOUL[index]:.2f}）  | {message}")''',
                '''escalation = []
for index, message in enumerate(ESCALATION_MESSAGES):
    answer = ts.call(message, ESCALATION_Q, sample_for(OFFLINE, message), f"升级人工·{index}").answers["is_human_escalation"]
    escalation.append(answer.noul)
    print(f"  {answer.noul:.2f}（官方公布 {DOC_PUBLISHED_NOUL[index]:.2f}）  | {message}")''')
    c.step("### 4.3 阈值设计：三路分流", '''YES = 0.8
NO = 0.2


def route_by_noul(noul):
    if noul < NO:
        return "机器人路径"
    if noul > YES:
        return "升级人工"
    return "人工审核（中间值）"


for message, noul in zip(ESCALATION_MESSAGES, escalation):
    print(f"  noul={noul:.2f}  {route_by_noul(noul):<14} | {message}")''')
    c.md("**观察与理解：** 官方公布值里，「我今天就必须解决」很紧急却没有要求找人（0.26），「你是机器人吗」暗示想找真人却没有直接开口（0.40）——这两条都落在中间地带，正是要交给代码阈值、进而交给人来决定的消息。"
         "中文译文上的真实概率以本次输出为准；某一条和官方公布值差得多，是一次运行的观察，不是结论。如果本次输出里没有一条落进中间地带，这本身是一个有效观察：中间档留给模型的中间值，不要为了凑齐三路去挪动阈值或改消息。")
    c.mode_step("### 4.4 Noul 对 Score：四位候选人的 Python 经验\n\n同一组候选人，Noul 问「Python 能力很强」，Score 问「有多少 Python 经验」。两个问题相互独立，放在同一次请求里。",
                '''PYTHON_CANDIDATES = [
    "我的经验主要是 Java 和 Go，没用过 Python。",
    "除了主要的 Java 工作，我偶尔用 Python 写写小脚本。",
    "上一份工作里我连续两年每天用 Python，主要是数据流水线。",
    "八年来我每天写 Python，包括维护一个大型 Django 代码库。",
]
PY_QUESTIONS = {
    "py_strong": Noul(instructions="该候选人的 Python 能力很强"),
    "py_xp": Score(instructions="该候选人有多少 Python 经验", criteria=[
        "完全没用过", "偶尔写小脚本", "工作中日常使用", "深厚专业能力"]),
}
PY_LEVELS = PY_QUESTIONS["py_xp"].criteria

# 官方 Noul 页为英文原文公布的值：Noul 0.03 / 0.14 / 0.81 / 0.92，Score 0.0 / 1.0 / 2.05 / 2.89
DOC_PUBLISHED_PY = {"noul": [0.03, 0.14, 0.81, 0.92], "score": [0.0, 1.0, 2.05, 2.89]}''',
                '''PYTHON_CANDIDATES = [
    "我的经验主要是 Java 和 Go，没用过 Python。",
    "除了主要的 Java 工作，我偶尔用 Python 写写小脚本。",
    "上一份工作里我连续两年每天用 Python，主要是数据流水线。",
    "八年来我每天写 Python，包括维护一个大型 Django 代码库。",
]
PY_QUESTIONS = {
    "py_strong": Noul(instructions="该候选人的 Python 能力很强"),
    "py_xp": Score(instructions="该候选人有多少 Python 经验", criteria=[
        "完全没用过", "偶尔写小脚本", "工作中日常使用", "深厚专业能力"]),
}
PY_LEVELS = PY_QUESTIONS["py_xp"].criteria

# 官方 Noul 页为英文原文公布的值：Noul 0.03 / 0.14 / 0.81 / 0.92，Score 0.0 / 1.0 / 2.05 / 2.89
DOC_PUBLISHED_PY = {"noul": [0.03, 0.14, 0.81, 0.92], "score": [0.0, 1.0, 2.05, 2.89]}
for candidate, noul, probabilities in zip(PYTHON_CANDIDATES, DOC_PUBLISHED_PY["noul"], [
        {0: 1.0, 1: 0.0, 2: 0.0, 3: 0.0}, {0: 0.0, 1: 1.0, 2: 0.0, 3: 0.0},
        {0: 0.0, 1: 0.0, 2: 0.95, 3: 0.05}, {0: 0.0, 1: 0.0, 2: 0.11, 3: 0.89}]):
    OFFLINE[candidate] = {"py_strong": fake_noul(noul), "py_xp": fake_score(probabilities, PY_LEVELS)}''')
    c.mode_step("每位候选人一次请求，同时拿到两种答案。",
                '''py_rows = []
for index, candidate in enumerate(PYTHON_CANDIDATES):
    resp = ts.call(candidate, PY_QUESTIONS, f"Python 经验·{index}")
    py_rows.append((resp.nouls["py_strong"].noul, resp.scores["py_xp"]))''',
                '''py_rows = []
for index, candidate in enumerate(PYTHON_CANDIDATES):
    resp = ts.call(candidate, PY_QUESTIONS, sample_for(OFFLINE, candidate), f"Python 经验·{index}")
    py_rows.append((resp.nouls["py_strong"].noul, resp.scores["py_xp"]))''')
    c.step("### 4.5 并排对比表", '''print(f"  {'#':<2} {'Noul':>6} {'官方':>6} {'Score':>7} {'官方':>6} {'conf':>6}  各级概率")
for index, (noul, score) in enumerate(py_rows):
    levels = "  ".join(f"L{level}={p:.2f}" for level, p in score.probabilities.items())
    print(f"  {index + 1:<2} {noul:>6.2f} {DOC_PUBLISHED_PY['noul'][index]:>6.2f} {score.score:>7.2f} "
          f"{DOC_PUBLISHED_PY['score'][index]:>6.2f} {score.confidence:>6.2f}  {levels}")''')
    c.md("""**观察与理解：**

- **Noul 给「是不是」**：它判断的是一个命题——「强」，值表示它成立的可能性。中间值可能意味着经验中等，也可能意味着情况不明；
- **Score 给「在哪一级」**：每个级别独立判断，候选人落在你写下的某个级别上或其附近，概率显示模型如何在级别之间分配判断；
- **Noul 不能回答「这位候选人究竟有多少年经验」**——只能用阈值把它粗切；
- **Score 不适合「是/否」**——如果只关心「该录不录」，Noul + 阈值更直接。

**选择原则**：想测程度用 Score；想要布尔/分类用 Noul——文档原话：**「如果两种类型看起来都合适，优先选择其答案能被你的代码直接使用的那一种。」**""")

    # ── 5. 进阶：结构化 ───────────────────────────────────────────
    c.md(f"""## 5. 进阶：结构化（Structured inputs）

`instructions`、Choice 选项、Score 级别、Noul 的 `criteria` 都接受 JSON 结构
（字符串 / 对象 / 数组 / `null`）。
本节：(a) 文档原例的发票三字段提取；(b) 结构化 Choice 选项的 `what/not_for/examples`；(c) 分类树遍历。

**何时对问题使用结构**：

- **结构有助于清晰性时**：一个问题有多个部分时，用 JSON 表达能让键自带标签；
- **问题需要支撑数据时**：schema、分类树、数据库行本身就是 JSON，直接用完整的 JSON 即可，
  **不要把它们序列化成字符串模板**。

| 字段 | 适用于 | 接受的形状 |
|---|---|---|
| `instructions` | Choice / Score / Noul | 字符串 / 对象 / 数组 / `null` |
| `criteria` 值（选项描述） | Choice | 同上 |
| `criteria` 条目（级别描述） | Score | 同上 |
| `criteria.true` 和 `criteria.false` | Noul | 同上 |

**字段名不是 API 的一部分**：`field` / `focus` / `what` / `not_for` / `examples` 由你来选，模型会连同值一起看到。""")
    c.step("### 5.1 结构化 instructions：发票三字段提取\n\n"
           "文档原例的发票：`Invoice #4471 issued March 3, 2026 to Beaver Dam Logistics for $12,840.00, net 30.`"
           "用一个请求同时问三个字段：发票号匹配、金额档位、付款条款档位。",
           '''INVOICE_TEXT = {"source_text": "Invoice #4471 issued March 3, 2026 to Beaver Dam Logistics for $12,840.00, net 30."}
FIELD = lambda name, kind, description, unit=None: (
    {"name": name, "type": kind, **({"unit": unit} if unit else {}), "description": description})
AMOUNT_BANDS = ["1,000 美元以下", "1,000–10,000 美元", "10,000–100,000 美元", "100,000–1,000,000 美元", "100 万美元以上"]
TERM_BANDS = ["货到即付", "Net 10", "Net 30", "Net 60", "Net 90"]
INVOICE_QUESTIONS = {
    "invoice_number_is_correct": Noul(instructions={
        "field": FIELD("invoice_number", "string", "发票上的编号"), "extracted_value": "4471",
        "question": "`extracted_value` 是否与 `source_text` 中的 `field` 匹配"}),
    "amount_due": Score(instructions={
        "field": FIELD("amount_due", "number", "发票应付总额", "USD"),
        "question": "`source_text` 中 `field` 的金额落在哪一档"}, criteria=AMOUNT_BANDS),
    "payment_terms": Score(instructions={
        "field": FIELD("payment_terms", "integer", "允许的付款天数", "days"),
        "question": "`source_text` 中 `field` 落在哪一档"}, criteria=TERM_BANDS),
}''')
    c.mode_step("调用并打印三字段答案。",
                '''inv_resp = ts.call(INVOICE_TEXT, INVOICE_QUESTIONS, "发票三字段")
print("模型:", inv_resp.model, "| 计费 input_tokens:", inv_resp.usage.input_tokens)
for name, a in inv_resp.answers.items():
    print(f"  {name:26} " + (f"noul={a.noul:.2f}" if a.type == "noul" else f"score={a.score:.2f}（{a.legend[round(a.score)]}）"))''',
                '''OFFLINE[state_key(INVOICE_TEXT)] = {
    "invoice_number_is_correct": fake_noul(0.98),
    "amount_due": fake_score({0: 0.0, 1: 0.0, 2: 1.0, 3: 0.0, 4: 0.0}, AMOUNT_BANDS),
    "payment_terms": fake_score({0: 0.0, 1: 0.0, 2: 1.0, 3: 0.0, 4: 0.0}, TERM_BANDS),
}
inv_resp = ts.call(INVOICE_TEXT, INVOICE_QUESTIONS, sample_for(OFFLINE, state_key(INVOICE_TEXT)), "发票三字段")
print("模型:", inv_resp.model, "| 计费 input_tokens:", inv_resp.usage.input_tokens)
for name, a in inv_resp.answers.items():
    print(f"  {name:26} " + (f"noul={a.noul:.2f}" if a.type == "noul" else f"score={a.score:.2f}（{a.legend[round(a.score)]}）"))''',
           "结构化 instructions 不增加调用次数：三个问题、两种原语，仍然是一次请求。token 数以本次输出为准。")
    c.mode_step("### 5.2 结构化 Choice 选项：用 `what / not_for / examples` 消歧\n\n"
                "两个易混的选项 `return_policy` / `return_status`——文档原例。结构化描述让边界更清晰。",
                '''RETURN_DISAMBIG = {"return_topic": Choice(
    instructions={"question": "客户在问哪个退货相关的话题",
                  "focus": "关注客户想了解的信息类别，而不是字面包含的词"},
    criteria={
        "return_policy": {"what": "能否退货与如何退货", "not_for": "已寄出退货的进度",
                          "examples": ["穿过的鞋还能退吗", "退货期是多久"]},
        "return_status": {"what": "已寄出退货的进度", "not_for": "能否退货与如何退货",
                          "examples": ["我的退货到了吗", "退款什么时候到账"]},
    })}
RETURN_TEXT = "我上周已经把鞋寄回去了，钱什么时候退给我？"

return_resp = ts.call(RETURN_TEXT, RETURN_DISAMBIG, "退货话题消歧")
ans = return_resp.answers["return_topic"]
print(f"  choice = {ans.choice!r}  conf = {ans.confidence:.2f}  probs = {ans.probabilities}")''',
                '''RETURN_DISAMBIG = {"return_topic": Choice(
    instructions={"question": "客户在问哪个退货相关的话题",
                  "focus": "关注客户想了解的信息类别，而不是字面包含的词"},
    criteria={
        "return_policy": {"what": "能否退货与如何退货", "not_for": "已寄出退货的进度",
                          "examples": ["穿过的鞋还能退吗", "退货期是多久"]},
        "return_status": {"what": "已寄出退货的进度", "not_for": "能否退货与如何退货",
                          "examples": ["我的退货到了吗", "退款什么时候到账"]},
    })}
RETURN_TEXT = "我上周已经把鞋寄回去了，钱什么时候退给我？"
OFFLINE[RETURN_TEXT] = {"return_topic": fake_choice({"return_policy": 0.0, "return_status": 1.0})}   # 官方公布：return_status，置信度 1.0

return_resp = ts.call(RETURN_TEXT, RETURN_DISAMBIG, sample_for(OFFLINE, RETURN_TEXT), "退货话题消歧")
ans = return_resp.answers["return_topic"]
print(f"  choice = {ans.choice!r}  conf = {ans.confidence:.2f}  probs = {ans.probabilities}")''')
    c.step("### 5.3 分类树遍历：商品部门分类\n\n"
           "文档原例：自行车水壶——可以归入「运动户外 > 骑行 > 自行车水壶架」或「家居厨房 > 饮具 > 水壶」。"
           "每一层问一个 Choice，选项是当前节点的子节点，选项的值是该子节点的子树：模型在选定分支之前先看到该分支下有什么。",
           '''PRODUCT_TEXT = "32oz 塑料瓶，带翻盖吸管。适配大多数自行车水壶架。"
TREE = {
    "运动户外": {"骑行": ["自行车水壶与水壶架", "自行车灯", "头盔"],
             "健身": ["瑜伽垫", "阻力带"], "户外": ["帐篷", "睡袋", "登山水袋"]},
    "家居厨房": {"饮具": ["水壶", "随行杯", "儿童水杯"], "炊具": ["锅具", "烘焙用具"]},
    "婴幼儿": ["学饮杯", "奶瓶加热器", "围嘴"],
}
TREE_QUESTIONS = {"department": Choice(instructions="这个商品属于哪个顶级部门", criteria=TREE)}''')
    c.mode_step("第一层分类调用。",
                '''tree_resp = ts.call(PRODUCT_TEXT, TREE_QUESTIONS, "分类树·第一层")
ans = tree_resp.answers["department"]
print(f"  choice = {ans.choice!r}  conf = {ans.confidence:.2f}  probs = {ans.probabilities}")''',
                '''OFFLINE[PRODUCT_TEXT] = {"department": fake_choice({"运动户外": 0.62, "家居厨房": 0.34, "婴幼儿": 0.04})}

tree_resp = ts.call(PRODUCT_TEXT, TREE_QUESTIONS, sample_for(OFFLINE, PRODUCT_TEXT), "分类树·第一层")
ans = tree_resp.answers["department"]
print(f"  choice = {ans.choice!r}  conf = {ans.confidence:.2f}  probs = {ans.probabilities}")''')
    c.step("由代码决定下一层要探索哪些分支：概率高于门槛的部门都保留。", '''EXPLORE_ABOVE = 0.25


def branches_to_explore(answer, above=EXPLORE_ABOVE):
    return sorted(((department, probability) for department, probability in answer.probabilities.items()
                   if probability > above), key=lambda item: -item[1])


for department, probability in branches_to_explore(ans):
    print(f"  {department}：{probability:.2f} → 下一层以 {list(TREE[department])} 为选项再问一次")''')
    c.md("""**观察与理解：** 官方文档说，答案上的 `probabilities` 会告诉你两个部门接近到什么程度、是否值得同时探索两个分支。
离线示例是「接近」的情形（0.62 对 0.34），两个分支都会被保留。真实运行里模型也可能给出很悬殊的分布（例如 0.99 对 0.01）：
那说明这件商品对模型没有歧义，只保留一个分支——两种结果都是有效观察，不要把示例里的接近当成模型的必然表现。
逐层往下、并在概率接近时保留多条候选路径的完整做法（束搜索）见本仓库第四章的[层级分类](../04_实战指南/16_层级分类.ipynb)。

子树可能很大；分支过大时，把值裁剪到它的直接子节点和一部分叶子。""")

    c.finish(
        "| 原语 | 字段 | 何时用 | 关键陷阱 |\n|---|---|---|---|\n"
        "| **Choice** | `choice` + `probabilities` + `confidence` | 已知、无序的选项集 | 给完整列表和 `other`；描述要能让选项彼此区分；标签是最大概率项 |\n"
        "| **Score** | `score` + `legend` + `probabilities` + `confidence` | 可用级别描述的连续谱 | 描述**情境**不描述程度；同一个分数可能来自不同分布；组合前先**归一化** |\n"
        "| **Noul** | `noul`（无 confidence） | 干净的「是/否」 | noul 不是程度量表；一题只问一件事；用三路分流（是 / 中间 / 否） |\n\n"
        "| 性质 | 在本笔记里怎么看到 |\n|---|---|\n"
        "| 一次请求多个问题，答案相互独立 | 1.3 的三种答案来自同一次请求；2.4 比较批量与逐条 |\n"
        "| 分数是概率加权期望值 | 3.3 的分数都能用各级概率乘级别编号复核 |\n"
        "| 不同分布可产生相同 score | 3.4 之后的两份人工分布：同为 1.0，置信度 0 对 1 |\n"
        "| 结构化输入不增加调用次数 | 5.1 三个字段一次请求 |\n"
        "| 答案形状不随输入语言改变，概率会 | 中译文上的真实输出和官方英文公布值并排列出 |\n\n"
        f"延伸阅读：官方 [Choice]({DOC}/primitives/choice) · [Score]({DOC}/primitives/score) · [Noul]({DOC}/primitives/noul) · "
        f"[进阶：结构]({DOC}/primitives/advanced)；下一章 {notebook_link('confidence', '置信度')}；"
        f"动手做完整流程见 {notebook_link('patterns', '架构模式')} 与[并行提问](../04_实战指南/03_并行提问.ipynb)、[实体对齐](../04_实战指南/09_实体对齐.ipynb)。",
        "把「这条工单该不该插队？」设计成三个原子 Score 并加权。(1) 三个维度各是什么？(2) 量表的级别数不同时要先做什么？(3) 权重该写在哪里？",
        "例如严重程度、客户挫败程度、报告质量各一个 Score；级别数不同就先除以各自的最高级别编号归一到 0–1；权重写在代码里（像 `WEIGHTS`），改权重不重新请求模型，也不改提示词。",
    )
    return c.save()


if __name__ == "__main__":
    print(build())
