"""生成置信度章：confidence 的三个公式、三路分流、随风险调整的阈值、措辞的影响、按置信度选粗细类。

正文只写公式和规则；某一次运行的概率放在输出里，不写进正文当结论。分支和阈值的两侧用固定答案检查。
"""
from notebook_support import Chapter, notebook_link, sources

DOC = "https://docs.typesafe.ai"


def build(variant="online"):
    c = Chapter("confidence", "TypeSafe 置信度实验（Confidence Lab）", "confidence",
                "读懂 Choice 与 Score 的 confidence 各自怎样由分布算出，学会按置信度把答案分成自动、谨慎、不行动三路，"
                "并按操作的风险调整阈值。",
                "| 📖 理论速览 | 三个公式、三条路径、阈值随风险调整 |\n"
                "| 1 | confidence 的本质：最大概率相同，置信度就相同 |\n"
                "| 2 | 三路分流：自动、待审核、转人工，以及 other |\n"
                "| 3 | 风险调整阈值：语音银行 |\n"
                "| 4 | 措辞怎样改变分布 |\n"
                "| 5 | 按置信度选粗类或细类 |", calls=22, variant=variant)
    c.prepare()
    c.mode_code(
        '''from types import SimpleNamespace


def entropy(probabilities):
    """分布的 Shannon 熵（单位 nat）：越大越平坦，和 confidence 不是同一个量。"""
    return 0.0 - sum(p * math.log(p) for p in probabilities.values() if p > 0)


def top_two_gap(probabilities):
    """第一名和第二名的概率差：只看前两名，不管其余概率怎么分布。"""
    first, second = sorted(probabilities.values(), reverse=True)[:2]
    return first - second


def fixed_choice(options, top, p_top):
    """构造单条固定 Choice 答案，用于无请求测试业务规则的阈值边界。"""
    others = [k for k in options if k != top]
    share = (1 - p_top) / len(others)
    probs = {k: p_top if k == top else share for k in options}
    n = len(probs)
    conf = round((max(probs.values()) - 1 / n) / (1 - 1 / n), 4)
    return SimpleNamespace(choice=top, probabilities=probs, confidence=conf)''',
        '''# 各节的输入在各自的章节里定义；离线示例紧跟在输入后面，以输入的原文为键。
OFFLINE = {}


def entropy(probabilities):
    """分布的 Shannon 熵（单位 nat）：越大越平坦，和 confidence 不是同一个量。"""
    return 0.0 - sum(p * math.log(p) for p in probabilities.values() if p > 0)


def top_two_gap(probabilities):
    """第一名和第二名的概率差：只看前两名，不管其余概率怎么分布。"""
    first, second = sorted(probabilities.values(), reverse=True)[:2]
    return first - second


def spread(options, top, p_top, **shares):
    """按选项构造一份示例分布：top 占 p_top，shares 指定其他选项的概率，没提到的记 0。"""
    probabilities = {option: 0.0 for option in options}
    probabilities.update(shares)
    probabilities[top] = p_top
    return fake_choice(probabilities)''',
    )

    # ── 理论速览 ─────────────────────────────────────────────────
    c.md(f"""## 📖 理论速览：confidence 是什么、怎么算、怎么用

以下内容提炼自官方文档的[置信度]({DOC}/confidence)页。

### confidence 由概率分布算出

所有 `Choice` 和 `Score` 答案都带 `probabilities`——各个选项或级别上的完整分布。
**分布的形状**才是不确定性的完整描述：集中在一个结果上就确定，分散就不确定。
`confidence` 把这个形状压缩成 0 到 1 的一个数：全部概率在一个结果上是 1，完全均分是 0。
`Noul` 没有这个字段——「是/否」两端的不确定性已经在单个 `noul` 值里。

三种问题各有一个公式（n 是选项数或级别数，p_max 是最大概率，m 是最可能的级别）：

| 问题 | 公式 | 只看什么 |
|---|---|---|
| Noul（若要一个同尺度的数） | `abs(2 × noul − 1)` | 离 0.5 有多远 |
| Choice | `(p_max − 1/n) / (1 − 1/n)`，即 `(n × p_max − 1) / (n − 1)` | **只有最大概率** |
| Score | `max(0, 1 − Σ p_i × abs(i − m) / MAD)`，MAD 是均匀分布下离中心级别的平均距离 | 概率离最可能级别有多远，离得越远扣得越多 |

Choice 的公式只看最大概率：`(0.6, 0.3, 0.1)` 和 `(0.6, 0.2, 0.2)` 的置信度相同。Score 的公式会区分
`(0, 0.5, 0.5)`（相邻两级各一半，0.25）和 `(0.5, 0, 0.5)`（两端各一半，0）。所以 Choice 的公式不能套在 Score 上。

### 「我不知道」是有用的信号

一个无法表达真实不确定性的系统，无论人还是机器，都无法被信任。答案的概率和由它算出的 confidence，
让模型能够说「这个我不太确定」，代码据此分流。

### 三条路径

| 置信度 | 动作 |
|---|---|
| 高 | 自动执行 |
| 中 | 谨慎推进：请用户确认、标记审核、补充信息 |
| 低 | 不要行动：转人工、请求澄清、回退到别的系统 |

分界画在哪里取决于出错的后果（见第 3 节）。官方建议从保守的阈值开始，用自己的数据测试，再按观察到的结果调整。

### 什么时候该看别的量

选项数固定时，Choice 的 confidence 只是最大概率的变换，同时检查两者不会带来新的信息。
要区分「第二名紧追」和「概率摊在很多选项上」，得看其余选项的概率、第一名与第二名的差距或比值，或者熵。
一个 Noul 的决策直接看它自己的值；一个 Score 的决策如果只取决于某一级，看那一级的概率。
官方给出的 Noul 起步阈值是 0.7 和 0.3，中间带给它单独的去处，不要四舍五入到任何一边。""")

    # ── 1. 本质 ───────────────────────────────────────────────────
    c.md("""## 1. confidence 的本质：最大概率相同，置信度就相同

先不请求模型，用两份人工分布看清公式。两份四选项分布的最大概率都是 0.6，形状却不同：
一份是「单峰」——其余三个选项平分剩下的 0.4；一份是「双峰」——第二名独占 0.4。
""")
    c.step("两份分布的 confidence 相同；熵和前两名差距不同。", '''SINGLE_PEAK = {"a": 0.6, "b": 0.13, "c": 0.13, "d": 0.14}
DOUBLE_PEAK = {"a": 0.6, "b": 0.4, "c": 0.0, "d": 0.0}

for name, p in [("单峰 0.6/0.13/0.13/0.14", SINGLE_PEAK), ("双峰 0.6/0.4/0/0", DOUBLE_PEAK)]:
    n = len(p)
    print(f"{name}: confidence={(max(p.values()) - 1 / n) / (1 - 1 / n):.3f}  "
          f"熵={entropy(p):.3f}  前两名差距={top_two_gap(p):.2f}")''', tags=["fixed-responses"])
    c.md("""两份分布的 confidence 都是 (0.6 − 1/4) / (3/4) = **0.467**，因为公式只看最大概率。
它们在另外两个量上不同：熵约 1.11 对 0.67（单峰的分布更平坦），前两名差距 0.46 对 0.20（双峰有一个紧追的第二名）。

**三个量反映的是分布的不同特征，要分开解释：**

- `confidence` 回答「最大概率比均分高出多少」，不能把「单峰更确定、双峰更不确定」读进它——它对这两种形状一视同仁；
- 前两名差距（或比值）回答「第一名赢得干不干净」，适合只在两个候选之间拿主意的决策；
- 熵回答「整体有多平坦」。

把 confidence 当成最大概率的「近似」是常见的误读：选项数固定时，它**就是**最大概率的线性变换，不是近似。""")
    c.step("### 1.2 一道五选项的部门路由题\n\n四个业务部门加一个 `other`：问候、闲聊或四个部门都装不下的请求有地方可去，不必被硬塞进某个部门。",
           '''DEPT_QUESTIONS = {"dept": Choice(
    instructions="由哪个团队处理这条工单",
    criteria={
        "returns": "换货、退货、错发或损坏",
        "shipping": "配送状态、延误、丢件",
        "billing": "扣款、发票、付款问题",
        "account": "登录、权限、个人资料、安全",
        "other": "以上都不是，例如只是一句问候，或看不出在请求什么",
    })}
TICKETS = [
    ("明确", "我跑鞋寄错尺码了，换一双"),
    ("明确", "我的订单还没到，能帮我查一下吗"),
    ("明确", "上周扣了我两次款，能退一次吗"),
    ("三件事都提到", "账号登不上，鞋子也晚到，还重复扣了款"),
    ("问候", "你好"),
]''')
    c.offline_step("离线示例：三条明确、一条双峰、一条问候（键为原始工单文本）。", '''OFFLINE.update({
    "我跑鞋寄错尺码了，换一双": {"dept": fake_choice({"returns": 1.0, "shipping": 0.0, "billing": 0.0, "account": 0.0, "other": 0.0})},
    "我的订单还没到，能帮我查一下吗": {"dept": fake_choice({"shipping": 1.0, "returns": 0.0, "billing": 0.0, "account": 0.0, "other": 0.0})},
    "上周扣了我两次款，能退一次吗": {"dept": fake_choice({"billing": 1.0, "returns": 0.0, "shipping": 0.0, "account": 0.0, "other": 0.0})},
    "账号登不上，鞋子也晚到，还重复扣了款": {"dept": fake_choice({"account": 0.54, "billing": 0.43, "shipping": 0.03, "returns": 0.0, "other": 0.0})},
    "你好": {"dept": fake_choice({"other": 0.90, "account": 0.06, "billing": 0.02, "returns": 0.01, "shipping": 0.01})},
})''')
    c.mode_step("对每条工单发起调用，记下 confidence、最大概率、第二名和熵。",
                '''ticket_answers = [
    (tag, text, ts.call(text, DEPT_QUESTIONS, f"部门路由·{index}").answers["dept"])
    for index, (tag, text) in enumerate(TICKETS, 1)
]
for tag, text, a in ticket_answers:
    print(f"[{tag}] choice={a.choice}  conf={a.confidence:.3f}  p_max={a.probabilities[a.choice]:.3f}  熵={entropy(a.probabilities):.3f}")
    print(f"        probs={a.probabilities}")''',
                '''ticket_answers = [
    (tag, text, ts.call(text, DEPT_QUESTIONS, sample_for(OFFLINE, text), f"部门路由·{index}").answers["dept"])
    for index, (tag, text) in enumerate(TICKETS, 1)
]
for tag, text, a in ticket_answers:
    print(f"[{tag}] choice={a.choice}  conf={a.confidence:.3f}  p_max={a.probabilities[a.choice]:.3f}  熵={entropy(a.probabilities):.3f}")
    print(f"        probs={a.probabilities}")''')
    c.md("""**观察与理解：** 三条「明确」的工单，概率几乎全在一个部门上，confidence 接近 1。「三件事都提到」的那条把概率分给了不止一个部门，
confidence 因此明显更低——这就是把 confidence（或最大概率）用于分流的价值；本次运行里它分给了谁、差多少，看上面的概率。
问候那条：有了 `other`，模型不必把它归进某个部门；它落在哪个选项、概率多大，以实际输出为准。""")

    # ── 2. 三路分流 ───────────────────────────────────────────────
    c.md(f"""## 2. 三路分流：自动、待审核、转人工

把第 1 节的答案按 confidence 分成三路。本节是「部门路由」这种**低风险**操作：分错了可以改派，所以中间档先分派再复核。
`other` 被选中时，无论置信度多高都不自动分派，而是请用户澄清——置信度高只说明模型确定「这不是业务请求」，不说明该去哪。

分界 0.9 和 0.5 是官方文档多次使用的起点（[置信度]({DOC}/confidence) · [按置信度路由]({DOC}/patterns/confidence-routing)），不是本教程验证出的最佳值。
每次分流都记下选项、概率和动作的理由，方便事后核对。""")
    c.step("定义三路分流函数。", '''AUTO_AT = 0.9      # 达到它：自动执行
HUMAN_BELOW = 0.5  # 低于它：不行动，转人工


def route_ticket(answer):
    top = answer.choice
    record = {"choice": top, "confidence": answer.confidence, "p_top": answer.probabilities[top]}
    if answer.confidence < HUMAN_BELOW:
        record["action"] = "转人工"
        record["reason"] = f"confidence {answer.confidence:.2f} < {HUMAN_BELOW}"
    elif top == "other":
        record["action"] = "请用户澄清"
        record["reason"] = "选中的是 other，没有可分派的目标"
    elif answer.confidence >= AUTO_AT:
        record["action"] = f"自动分派给 {top}"
        record["reason"] = f"confidence {answer.confidence:.2f} ≥ {AUTO_AT}"
    else:
        record["action"] = f"分派给 {top}，标记待审核"
        record["reason"] = f"{HUMAN_BELOW} ≤ confidence {answer.confidence:.2f} < {AUTO_AT}"
    return record''')
    c.step("把五条工单的答案逐条分流。", '''for tag, text, answer in ticket_answers:
    print(tag, "→", route_ticket(answer))''')
    c.mode_step("用固定答案检查每条分支和两个阈值的两侧（不发请求）。",
                '''def at(top, p_top):
    return fixed_choice(DEPT_QUESTIONS["dept"].criteria, top, p_top)


for label, answer in [
    ("billing，最大概率 0.95", at("billing", 0.95)),     # 五选项：confidence 0.9375 → 自动
    ("billing，最大概率 0.91", at("billing", 0.91)),     # confidence 0.8875 → 待审核
    ("billing，最大概率 0.59", at("billing", 0.59)),     # confidence 0.4875 → 转人工
    ("other，最大概率 0.99", at("other", 0.99)),         # 置信度很高，仍然只澄清
]:
    record = route_ticket(answer)
    print(f"{label}: confidence={record['confidence']:.4f} → {record['action']}")''',
                '''def at(top, p_top):
    others = [k for k in DEPT_QUESTIONS["dept"].criteria if k != top]
    share = (1 - p_top) / len(others)
    return fake_choice({k: p_top if k == top else share for k in DEPT_QUESTIONS["dept"].criteria})


for label, answer in [
    ("billing，最大概率 0.95", at("billing", 0.95)),     # 五选项：confidence 0.9375 → 自动
    ("billing，最大概率 0.91", at("billing", 0.91)),     # confidence 0.8875 → 待审核
    ("billing，最大概率 0.59", at("billing", 0.59)),     # confidence 0.4875 → 转人工
    ("other，最大概率 0.99", at("other", 0.99)),         # 置信度很高，仍然只澄清
]:
    record = route_ticket(answer)
    print(f"{label}: confidence={record['confidence']:.4f} → {record['action']}")''', tags=["fixed-responses"])
    c.md("""**观察与理解：** 五个选项时，confidence 0.9 相当于最大概率 0.92，0.5 相当于 0.6——选项数变了，同一个 confidence 对应的最大概率就变了。
所以阈值要么按题目分别定，要么直接定在「要执行的那个选项的概率」上（第 3 节就是这么做的）。
真实运行里，五条工单不一定把四条分支都走到（例如一条都没有落进「待审核」）：这是这批样本在当前阈值下的分布，
上面的固定答案才负责验证每条分支。代码层面，三路分流只是 `if-elif-else`；难点不在代码，而在阈值要用自己数据上的错误代价来定。

> **2026-12-17 版本迁移案例 A（换模型后，业务阈值可以直接沿用吗？）**：对同一条多意图工单“账号登不上，鞋子也晚到，还重复扣了款”，`jev-1.14.0` 与 `jev-1.16.0` 都选中 `billing`，但分布不同：`1.14` 最高概率 `0.54`、`confidence = 0.42`；`1.16` 最高概率 `0.46`、`confidence = 0.32`。在默认 `0.50` 转人工门槛下两者动作一致；若课堂演算把转人工门槛改为 `0.40`（自动分派仍为 `0.90`），旧版会“分派并待审核”，新版会“转人工”。**`0.40` 仅作教学演算，不是建议的上线值**——升级模型版本后，必须用带标注数据重新核验阈值。""")

    # ── 3. 风险调整阈值 ───────────────────────────────────────────
    c.md(f"""## 3. 风险调整阈值：同一个概率，在不同风险下走不同分支

官方文档用语音银行说明「阈值随风险调整」：同样是模型给出 0.8 左右的把握，**播报余额**可以直接做，
**批准转账**必须先确认——错的后果不同。官方示例的阈值直接定在「被选中的那个选项的概率」上：

| 条件（p 是被选中选项的概率） | 动作 |
|---|---|
| p < 0.67（任何意图） | 转人工：被选中的选项至少有三分之一的概率是错的 |
| `check_balance`，p ≥ 0.67 | 直接播报余额：错了不过是再听一遍 |
| `approve_transfer`，0.67 ≤ p ≤ 0.93 | 先向用户核实意图 |
| `approve_transfer`，p > 0.93 | 确认后执行 |
| 其他意图 | 转人工 |

三个选项时 confidence 和 p 可以互相换算：confidence = (3 × p − 1) / 2，所以 p = 0.67 相当于 confidence 0.5，
p = 0.93 相当于 confidence 0.9。定在 p 上的好处是任何人都读得懂：「只在选错的概率低于三分之一时才行动」。
""")
    c.step("### 3.1 定义问题和阈值表", '''BANK_QUESTIONS = {"intent": Choice(
    instructions="用户想执行什么操作？",
    criteria={"check_balance": "查询账户余额", "approve_transfer": "批准待确认的转账",
              "other": "其他事情，包括咨询账户问题和与银行无关的请求"})}

THRESHOLDS = {                       # 都定在被选中选项的概率上
    "floor": 0.67,                   # 任何意图低于它：转人工
    "check_balance": 0.67,           # 低风险：达到下限即可
    "approve_transfer": 0.93,        # 高风险：高于它才“确认后执行”，否则先核实
}''')
    c.step("### 3.2 四条语音指令", '''BANK_COMMANDS = [
    ("明确低风险", "帮我查一下储蓄卡余额"),
    ("明确高风险", "确认批准那笔五万的转账"),
    ("含糊", "嗯…那个…关于我的账户"),
    ("与银行无关", "来点爵士乐吧"),
]''')
    c.offline_step("离线示例：高、中、低三档各有一例（键为原始指令文本）。", '''OFFLINE.update({
    "帮我查一下储蓄卡余额": {"intent": fake_choice({"check_balance": 0.97, "approve_transfer": 0.01, "other": 0.02})},
    "确认批准那笔五万的转账": {"intent": fake_choice({"approve_transfer": 0.90, "check_balance": 0.04, "other": 0.06})},
    "嗯…那个…关于我的账户": {"intent": fake_choice({"other": 0.45, "check_balance": 0.35, "approve_transfer": 0.20})},
    "来点爵士乐吧": {"intent": fake_choice({"other": 0.96, "check_balance": 0.01, "approve_transfer": 0.03})},
})''')
    c.mode_step("### 3.3 按阈值表路由。每条指令是一个独立的 state，各发一次请求。",
                '''def handle_bank_command(answer):
    intent, p = answer.choice, answer.probabilities[answer.choice]
    if p < THRESHOLDS["floor"]:
        return "转人工", f"被选中选项的概率 {p:.2f} < {THRESHOLDS['floor']}"
    if intent == "check_balance":
        return "直接播报余额", f"低风险，概率 {p:.2f} ≥ {THRESHOLDS['check_balance']}"
    if intent == "approve_transfer":
        if p > THRESHOLDS["approve_transfer"]:
            return "确认后执行转账", f"高风险，概率 {p:.2f} > {THRESHOLDS['approve_transfer']}"
        return "先向用户核实意图", f"高风险，概率 {p:.2f} 未超过 {THRESHOLDS['approve_transfer']}"
    return "转人工", "不是可以自动执行的银行操作"


bank_answers = []
for index, (label, text) in enumerate(BANK_COMMANDS, 1):
    a = ts.call(text, BANK_QUESTIONS, f"语音银行·{index}").answers["intent"]
    bank_answers.append((label, a))
    action, reason = handle_bank_command(a)
    print(f"[{label}] intent={a.choice}（p={a.probabilities[a.choice]:.2f}, conf={a.confidence:.2f}）→ {action}；{reason}")''',
                '''def handle_bank_command(answer):
    intent, p = answer.choice, answer.probabilities[answer.choice]
    if p < THRESHOLDS["floor"]:
        return "转人工", f"被选中选项的概率 {p:.2f} < {THRESHOLDS['floor']}"
    if intent == "check_balance":
        return "直接播报余额", f"低风险，概率 {p:.2f} ≥ {THRESHOLDS['check_balance']}"
    if intent == "approve_transfer":
        if p > THRESHOLDS["approve_transfer"]:
            return "确认后执行转账", f"高风险，概率 {p:.2f} > {THRESHOLDS['approve_transfer']}"
        return "先向用户核实意图", f"高风险，概率 {p:.2f} 未超过 {THRESHOLDS['approve_transfer']}"
    return "转人工", "不是可以自动执行的银行操作"


bank_answers = []
for index, (label, text) in enumerate(BANK_COMMANDS, 1):
    a = ts.call(text, BANK_QUESTIONS, sample_for(OFFLINE, text), f"语音银行·{index}").answers["intent"]
    bank_answers.append((label, a))
    action, reason = handle_bank_command(a)
    print(f"[{label}] intent={a.choice}（p={a.probabilities[a.choice]:.2f}, conf={a.confidence:.2f}）→ {action}；{reason}")''')
    c.mode_step("用固定答案把阈值表的每一行和阈值的两侧各走一遍（不发请求）。",
                '''def bank(intent, p):
    return fixed_choice(BANK_QUESTIONS["intent"].criteria, intent, p)


for label, answer in [
    ("check_balance p=0.66", bank("check_balance", 0.66)),
    ("check_balance p=0.67", bank("check_balance", 0.67)),
    ("approve_transfer p=0.67", bank("approve_transfer", 0.67)),
    ("approve_transfer p=0.93", bank("approve_transfer", 0.93)),
    ("approve_transfer p=0.94", bank("approve_transfer", 0.94)),
    ("other p=0.99", bank("other", 0.99)),
]:
    print(f"{label}: confidence={answer.confidence:.4f} → {handle_bank_command(answer)[0]}")''',
                '''def bank(intent, p):
    others = [k for k in BANK_QUESTIONS["intent"].criteria if k != intent]
    share = (1 - p) / len(others)
    return fake_choice({k: p if k == intent else share for k in BANK_QUESTIONS["intent"].criteria})


for label, answer in [
    ("check_balance p=0.66", bank("check_balance", 0.66)),
    ("check_balance p=0.67", bank("check_balance", 0.67)),
    ("approve_transfer p=0.67", bank("approve_transfer", 0.67)),
    ("approve_transfer p=0.93", bank("approve_transfer", 0.93)),
    ("approve_transfer p=0.94", bank("approve_transfer", 0.94)),
    ("other p=0.99", bank("other", 0.99)),
]:
    print(f"{label}: confidence={answer.confidence:.4f} → {handle_bank_command(answer)[0]}")''', tags=["fixed-responses"])
    c.step("统计本次运行里三种动作各出现了几次。", '''from collections import Counter

for action, count in Counter(handle_bank_command(a)[0] for _, a in bank_answers).items():
    print(f"  {action}：{count} 次")''',
           "模型对说得清楚的指令往往非常确定，对说不清的直接落到别的选项，「先核实」这一档在真实运行里可能一次都碰不到——这本身是一个有效的观察，说明中间档是为行为分布变化预留的安全网。")

    # ── 4. 措辞 ───────────────────────────────────────────────────
    c.md("""## 4. 措辞怎样改变分布

state 不变，只改问题的 `instructions`：一种问得很宽，一种限定「首要问题」，一种限定「按叙述顺序的第一件事」。
限定越具体，模型越不必在几个话题之间分摊概率。但**一次运行里的三个数字不能证明「越窄越好」**：
哪种问法更合适，要用带标注的数据比较分对的比例，而不只看置信度的高低。
""")
    c.step("### 4.1 同一 state，三种问法", '''SAME_STATE = (
    "上周下的订单（编号 98423）被扣了两次钱。"
    "更新之后账号一直登录不上，希望能尽快加一个 Apple Pay 的支持。"
)
CRITERIA = {
    "returns": "换货、退货、错发或损坏", "shipping": "配送状态、延误、丢件",
    "billing": "扣款、发票、付款问题", "account": "登录、权限、个人资料、安全",
}
WORDINGS = [
    "判断这条支持工单的大类",
    "判断这条支持工单的首要问题类别（忽略次要话题）",
    "判断这条工单第一个提到的问题属于哪个部门，按客户叙述顺序",
]
WORDING_QUESTIONS = [{"dept": Choice(instructions=wording, criteria=CRITERIA)} for wording in WORDINGS]''')
    c.offline_step("离线示例：三种问法的分布不同。", '''OFFLINE[SAME_STATE] = [
    {"dept": fake_choice({"billing": 0.62, "account": 0.21, "returns": 0.09, "shipping": 0.08})},
    {"dept": fake_choice({"billing": 0.80, "account": 0.12, "returns": 0.04, "shipping": 0.04})},
    {"dept": fake_choice({"billing": 0.95, "account": 0.03, "returns": 0.01, "shipping": 0.01})},
]''')
    c.mode_step("### 4.2 三种问法逐个请求，比较 confidence 和最大概率",
                '''wording_answers = [
    ts.call(SAME_STATE, questions, f"措辞·版本{index + 1}").answers["dept"]
    for index, questions in enumerate(WORDING_QUESTIONS)
]
print(f"  {'版本':<4} {'choice':<10} {'confidence':>10} {'p_max':>7}  问法")
for index, (wording, a) in enumerate(zip(WORDINGS, wording_answers), 1):
    print(f"  v{index:<3} {a.choice:<10} {a.confidence:>10.3f} {a.probabilities[a.choice]:>7.3f}  {wording}")''',
                '''wording_answers = [
    ts.call(SAME_STATE, questions, sample_for(OFFLINE, SAME_STATE)[index], f"措辞·版本{index + 1}").answers["dept"]
    for index, questions in enumerate(WORDING_QUESTIONS)
]
print(f"  {'版本':<4} {'choice':<10} {'confidence':>10} {'p_max':>7}  问法")
for index, (wording, a) in enumerate(zip(WORDINGS, wording_answers), 1):
    print(f"  v{index:<3} {a.choice:<10} {a.confidence:>10.3f} {a.probabilities[a.choice]:>7.3f}  {wording}")''')
    c.md("""**观察与理解：** 三个版本给出的分布、置信度各是多少，看上面的表。它们之间差多少、朝哪个方向差，是这一次运行在这一条工单上的表现。
要把「限定更具体的问法更好」变成结论，需要一批带标注的工单，比较三种问法下**标签分对的比例**，
以及各有多少条会被阈值送去人工——更高的置信度本身不是更好的证据。""")

    # ── 5. 粗细类 ─────────────────────────────────────────────────
    c.md(f"""## 5. 按置信度选粗类或细类

官方的[使用置信度进行分类]({DOC}/cookbooks/classification_using_confidence)实战指南：把 60 份 SEC 年报归入 75 个行业组（每份一个 Choice），
再读答案自身的 confidence——有把握就报告行业组，没把握就报告它所在的大类。大类由细类直接推导，**不需要第二次调用**。

那篇指南在 `jev-1.12` 上（2026-08-12）报告的数字：置信度阈值 0.9 把 60 份对半分开；有把握的一半，硬报行业组十次有九次是对的；
没把握的一半，硬报只有 40% 对，改报大类后是 70%；总体「有用的答案」从 39/60 变成 48/60。
这些是指南作者在英文年报上的结果。本节用十条中文工单演示同样的**机制**；这些工单没有人工标注的期望类别，
所以这里只报告各档的数量，**不报告准确率**。""")
    c.step("### 5.1 定义细类、每个细类的描述，以及它所属的大类\n\n选项的描述要说明这个细类装什么；`other` 让信息太少的工单有地方可去。",
           '''FINE_LABELS = {
    "refund": "退款、重复扣款、退还多收的费用",
    "exchange": "换货、换尺码、换颜色",
    "logistics": "配送延误、包裹丢失、运输损坏",
    "account": "登录、密码、账号安全",
    "product": "购买前的产品咨询、比价",
    "other": "以上都不是，或信息太少，看不出在请求什么",
}
COARSE_OF = {"refund": "财务", "exchange": "售后", "logistics": "售后", "account": "账户", "product": "售前"}
CATEGORY_QUESTIONS = {"category": Choice(instructions="这条客服工单属于哪个具体类别", criteria=FINE_LABELS)}''')
    c.step("### 5.2 十条客服工单：从「明显」到「极不确定」", '''SUPPORT_TICKETS = [
    "我的快递已经显示派送中 5 天了但还没收到",
    "上周扣了我两次款，请把第二次退给我",
    "我账号登不上去了，提示密码错误",
    "你们的产品 A 和产品 B 哪个更划算",
    "你们这个服务让我有点不满意…",
    "能不能换个颜色",
    "嗯…那个…",
    "哦",
    "？",
    "我之前问过的问题能帮我看看吗",
]''')
    c.offline_step("离线示例：前四条有把握，中间两条中等，后四条信息太少（键为原始工单文本）。", '''OFFLINE.update({
    "我的快递已经显示派送中 5 天了但还没收到": {"category": spread(FINE_LABELS, "logistics", 0.96, other=0.02, refund=0.01, exchange=0.01)},
    "上周扣了我两次款，请把第二次退给我": {"category": spread(FINE_LABELS, "refund", 0.95, logistics=0.03, other=0.01, account=0.01)},
    "我账号登不上去了，提示密码错误": {"category": spread(FINE_LABELS, "account", 0.93, other=0.04, refund=0.02, product=0.01)},
    "你们的产品 A 和产品 B 哪个更划算": {"category": spread(FINE_LABELS, "product", 0.93, account=0.04, other=0.02, exchange=0.01)},
    "你们这个服务让我有点不满意…": {"category": spread(FINE_LABELS, "other", 0.55, refund=0.20, exchange=0.15, logistics=0.10)},
    "能不能换个颜色": {"category": spread(FINE_LABELS, "exchange", 0.50, other=0.30, logistics=0.12, refund=0.08)},
    "嗯…那个…": {"category": spread(FINE_LABELS, "other", 0.46, account=0.22, refund=0.18, exchange=0.14)},
    "哦": {"category": spread(FINE_LABELS, "other", 0.44, account=0.22, product=0.20, exchange=0.14)},
    "？": {"category": spread(FINE_LABELS, "other", 0.42, refund=0.16, exchange=0.16, account=0.16, logistics=0.10)},
    "我之前问过的问题能帮我看看吗": {"category": spread(FINE_LABELS, "other", 0.60, account=0.15, logistics=0.13, refund=0.12)},
})''')
    c.step("### 5.3 包成一个函数：有把握报细类，没把握报大类，选了 other 就请用户澄清", '''CONFIDENT_AT = 0.9


def classify_with_fallback(answer, coarse_of=COARSE_OF, threshold=CONFIDENT_AT):
    fine = answer.choice
    record = {"fine_choice": fine, "confidence": answer.confidence}
    if fine == "other":
        record.update(label=None, level="澄清", reason="模型选了 other，没有可报告的类别")
    elif answer.confidence >= threshold:
        record.update(label=fine, level="细类", reason=f"confidence {answer.confidence:.2f} ≥ {threshold}")
    else:
        record.update(label=coarse_of[fine], level="粗类",
                      reason=f"confidence {answer.confidence:.2f} < {threshold}，退到大类")
    return record''')
    c.mode_step("逐条分类并显示。",
                '''fallback = []
for index, text in enumerate(SUPPORT_TICKETS, 1):
    a = ts.call(text, CATEGORY_QUESTIONS, f"粗细类·{index}").answers["category"]
    record = classify_with_fallback(a)
    fallback.append(record)
    print(f"  {a.choice:9s} conf={a.confidence:.2f}  → {record['level']} {record['label'] or ''}   | {text}")''',
                '''fallback = []
for index, text in enumerate(SUPPORT_TICKETS, 1):
    a = ts.call(text, CATEGORY_QUESTIONS, sample_for(OFFLINE, text), f"粗细类·{index}").answers["category"]
    record = classify_with_fallback(a)
    fallback.append(record)
    print(f"  {a.choice:9s} conf={a.confidence:.2f}  → {record['level']} {record['label'] or ''}   | {text}")''')
    c.mode_step("统计各档的数量；再用固定答案检查阈值两侧和 other（不发请求）。",
                '''for level in ("细类", "粗类", "澄清"):
    print(f"  {level}：{sum(r['level'] == level for r in fallback)} 条")

print()
for label, answer in [
    ("refund，最大概率 0.92", fixed_choice(FINE_LABELS, "refund", 0.92)),   # 六选项：confidence 0.904 → 细类
    ("refund，最大概率 0.91", fixed_choice(FINE_LABELS, "refund", 0.91)),   # confidence 0.892 → 粗类
    ("other，最大概率 0.99", fixed_choice(FINE_LABELS, "other", 0.99)),
]:
    record = classify_with_fallback(answer)
    print(f"{label}: confidence={record['confidence']:.4f} → {record['level']} {record['label'] or ''}")''',
                '''for level in ("细类", "粗类", "澄清"):
    print(f"  {level}：{sum(r['level'] == level for r in fallback)} 条")

print()
for label, answer in [
    ("refund，最大概率 0.92", spread(FINE_LABELS, "refund", 0.92)),   # 六选项：confidence 0.904 → 细类
    ("refund，最大概率 0.91", spread(FINE_LABELS, "refund", 0.91)),   # confidence 0.892 → 粗类
    ("other，最大概率 0.99", spread(FINE_LABELS, "other", 0.99)),
]:
    record = classify_with_fallback(answer)
    print(f"{label}: confidence={record['confidence']:.4f} → {record['level']} {record['label'] or ''}")''', tags=["fixed-responses"])
    c.md("""**观察与理解：** 六个选项时 confidence 0.9 相当于最大概率 0.917。十条里各档有几条，看上面的统计。
某一档是 0 条也是有效结果（例如模型把十条都答得很确定，没有一条需要退到大类）：它说明的是这批工单和这个阈值的关系，不是分支不存在，
阈值两侧由上面的固定答案验证。
每条工单只发一次请求；退到大类、请用户澄清都是在代码里完成的，不增加调用。
要评价这个策略好不好，需要给每条工单标上正确的细类：分别数一数「有把握」和「没把握」两组里细类分对的比例，
再比较硬报细类和退到大类两种策略——指南里的 90% / 40% / 70% 就是这样算出来的。""")

    c.finish(
        "| 性质 | 怎么看到 |\n|---|---|\n"
        "| Choice 的 confidence 只由最大概率决定 | 1. 两份最大概率同为 0.6 的分布，confidence 同为 0.467 |\n"
        "| 熵、前两名差距反映分布的其他特征 | 同上两份分布：熵 1.11 对 0.67，差距 0.46 对 0.20 |\n"
        "| Score 的 confidence 还看离峰值的距离 | 速览里的公式；两端各一半是 0，相邻各一半是 0.25 |\n"
        "| Noul 没有 confidence | 它的值本身就是「是」的概率 |\n"
        "| 三路分流与 other | 2. 固定答案走遍每条分支和阈值两侧 |\n"
        "| 阈值随风险调整 | 3. 查余额 0.67，批准转账 0.93，定在被选中选项的概率上 |\n"
        "| 措辞改变分布 | 4. 三种问法的输出并排，不据一次运行下结论 |\n"
        "| 按置信度退到大类，不加调用 | 5. 没有标注就只报数量，不报准确率 |\n\n"
        f"延伸阅读：官方 [置信度]({DOC}/confidence) · [按置信度路由]({DOC}/patterns/confidence-routing) · "
        f"[按概率路由]({DOC}/patterns/probability-routing) · [使用置信度进行分类]({DOC}/cookbooks/classification_using_confidence)；"
        f"上一章 {notebook_link('primitives', '原语')}；下一章 {notebook_link('build_with_typesafe', '应用构建')}；"
        f"动手练习见[基于置信度的分类](../04_实战指南/18_基于置信度的分类.ipynb)。",
        "你们团队要把工单自动分派给三个组。(1) 阈值该定在 confidence 上，还是定在被选中选项的概率上？为什么？"
        "(2) 三个组之外还要不要 `other`？(3) 修改 `instructions` 之后置信度普遍升高，能不能说明新问法更好？",
        "(1) 定在被选中选项的概率上更好读：「选错的概率低于多少才自动执行」；选项数固定时两者可以互相换算。"
        "(2) 要有，并且选中它时请求澄清，不自动分派。(3) 不能，置信度升高只说明分布更集中；"
        "要用带标注的工单比较分对的比例和送去人工的比例。",
    )
    return c.save()


if __name__ == "__main__":
    print(build())
