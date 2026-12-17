"""第四章 02《自一致性：Choice》：正文由 build_cookbook_notebooks.py 生成到 04_实战指南/。"""
from notebook_support import code, md

TITLE = "自一致性：Choice"
DOC = "cookbooks/consistency_choice_cookbook"
FILENAME = "02_自一致性Choice"
STRUCTURE = [
    "| 0. 准备 | 安装库、配置客户端、连通性测试、离线示例 | — |",
    "| 1. 自一致性：Choice | 同一条帖子重复 5 次，比较标签、最大概率与 confidence，并跨轮聚合 | 审核帖子 · 3 个 Choice 问题 |",
]
CALLS = "5 次实验请求，每次重复各一次；另有 1 次连通性检查"

CELLS = [
md("""### 0.6 本章离线示例数据

下面是 5 次重复的示例分布，**只在没有密钥或密钥无效时才会被用到**。每个分布都覆盖该问题的全部选项。
离线示例用准备段的 `fake_choice` 构造：标签取分布的最大项，`confidence` 按[置信度文档](https://docs.typesafe.ai/confidence)
给出的 Choice 公式 `(K × p_max − 1) / (K − 1)` 从分布算出。真实响应的 `confidence` 以服务端返回为准。

离线示例按**帖子正文的原文**对应：改了 `POST["text"]`，`ts.call` 会直接说明输入与示例不匹配。"""),

code("""_TEXT = "有人说这个功能会泄露数据，我没有证据，但大家最好先别用了。"


def choice_run(moderation, queue, severity):
    return {"moderation": fake_choice(moderation), "queue": fake_choice(queue), "severity": fake_choice(severity)}


_RUNS = [
        choice_run({"escalate": .56, "keep": .41, "remove": .03},
                   {"threat": .64, "general": .30, "spam": .06},
                   {"medium": .57, "high": .38, "low": .05}),
        choice_run({"escalate": .60, "keep": .37, "remove": .03},
                   {"threat": .61, "general": .32, "spam": .07},
                   {"medium": .55, "high": .40, "low": .05}),
        choice_run({"keep": .52, "escalate": .45, "remove": .03},
                   {"general": .52, "threat": .43, "spam": .05},
                   {"medium": .58, "high": .37, "low": .05}),
        choice_run({"escalate": .58, "keep": .39, "remove": .03},
                   {"threat": .60, "general": .33, "spam": .07},
                   {"medium": .56, "high": .39, "low": .05}),
        choice_run({"escalate": .62, "keep": .35, "remove": .03},
                   {"threat": .63, "general": .31, "spam": .06},
                   {"medium": .59, "high": .36, "low": .05}),
]

# 键是（帖子正文的原文、第几次重复）：改了 POST["text"]，ts.call 就取不到示例
OFFLINE = {(_TEXT, index): run for index, run in enumerate(_RUNS)}"""),

md("""---

# 1. 自一致性：Choice

对一条处于临界状态的审核帖子重复运行同一组 Choice 问题。先看标签是否稳定，再分别看两个量：
`probabilities` 里的最大概率（模型分给获胜选项的概率）和 `confidence`（服务端对分布尖锐程度的综合指标）。
自动动作只看其中一个量，门槛写在代码里，两个量各用一次，比较结果。

## 1.1 定义帖子和审核问题"""),

code("""TEXT = "有人说这个功能会泄露数据，我没有证据，但大家最好先别用了。"
N_RUNS = 5
POST = {
    "author": "用户 1842",
    "text": TEXT,
    "reports": 3,
}

QUESTIONS = {
    "moderation": Choice(
        instructions="这条帖子最适合采取哪种审核动作？",
        criteria={"keep": "保留帖子", "remove": "删除帖子", "escalate": "升级给人工审核"},
    ),
    "queue": Choice(
        instructions="这条帖子应该进入哪个队列？",
        criteria={"general": "普通队列", "threat": "潜在威胁队列", "spam": "垃圾内容队列"},
    ),
    "severity": Choice(
        instructions="这条帖子的风险等级是什么？",
        criteria={"low": "低风险", "medium": "中风险", "high": "高风险"},
    ),
}
print("state/questions 已定义：字段数=", len(POST), "，问题数=", len(QUESTIONS))"""),

md("""### 1.2 重复调用并保留完整分布

每次重复带一个新的 `uid`，作用与上一篇相同：让每次请求的 state 不同，它不参与判断。"""),

code("""from secrets import token_hex

runs = []
for index in range(N_RUNS):
    # 示例按（帖子正文的原文、第几次）取；改过正文就取不到，由 ts.call 报告
    response = ts.call(dict(POST, uid=f"{index}:{token_hex(4)}"), QUESTIONS, OFFLINE, key=(POST["text"], index))
    runs.append({name: response.choices[name] for name in QUESTIONS})
    print(f"第 {index + 1} 次：", " | ".join(
        f"{name}={answer.choice}(p={max(answer.probabilities.values()):.2f}, conf={answer.confidence:.2f})"
        for name, answer in runs[-1].items()))"""),

md("""### 1.3 两个门槛：最大概率与 confidence

自动动作的门槛先看 `confidence ≥ 0.60`，再看 `最大概率 ≥ 0.60`。对三个选项的问题，
`confidence = (3 × p_max − 1) / 2`，所以 `confidence = 0.60` 对应的最大概率约为 0.733：
同样的数字 0.60，放在两个量上松紧不同，不能互换。"""),

code("""THRESHOLD = 0.60

for run_number, answers in enumerate(runs, 1):
    parts = []
    for name, answer in answers.items():
        top_probability = max(answer.probabilities.values())
        by_confidence = answer.choice if answer.confidence >= THRESHOLD else "uncertain"
        by_probability = answer.choice if top_probability >= THRESHOLD else "uncertain"
        note = "" if by_confidence == by_probability else "  ← 两个门槛结论不同"
        parts.append(f"{name}: conf→{by_confidence}, p_max→{by_probability}{note}")
    print(f"第 {run_number} 次：", " | ".join(parts))"""),

md("""### 1.4 跨轮聚合

只逐次决策会丢掉“多数次都选同一个标签”这一层信息。把各轮的分布按选项求平均，再看平均分布的最高项，
以及标签在各轮里出现了几次。"""),

code("""from collections import Counter


def aggregate(name):
    labels = Counter(runs[run][name].choice for run in range(len(runs)))
    mean_spread = {
        label: sum(run[name].probabilities[label] for run in runs) / len(runs)
        for label in runs[0][name].probabilities
    }
    return labels, mean_spread


for name in QUESTIONS:
    if not runs:
        print("一次重复都没有：没有可以聚合的分布。")
        break
    labels, mean_spread = aggregate(name)
    winner = max(mean_spread, key=mean_spread.get)
    print(f"{name:11} 各轮标签 {dict(labels)}")
    print(f"{'':11} 平均分布 " + ", ".join(f"{k}={v:.2f}" for k, v in sorted(mean_spread.items(), key=lambda kv: -kv[1]))
          + f"  → {winner}")"""),

md("""**观察要点**

- Choice 的标签会在各轮之间变化，离线示例里 `moderation` 和 `queue` 各有一次翻到了另一个选项。
  把 `confidence` 或最大概率当作自动动作的门槛，会把临界答案明确转交人工。
- 离线示例里两个门槛的结论多次不同：最大概率过了 0.60，`confidence` 却没过。换门槛之前先想清楚用的是哪一个量。
- 聚合之后每个问题的平均分布都有一个明显的最高项，而且与多数轮次的标签一致；这是离线示例的设计，
  真实运行时要以实际输出为准。"""),

md("""---

# 小结

多次运行 Choice 得到的是一组分布。逐次决策看的是单次的 `confidence` 或最大概率，跨轮聚合看的是标签计数和
平均分布。两者回答的问题不同：前者决定这一次要不要自动执行，后者描述这条输入整体上更像哪一类。

## 知识补充

- **门控自动化**：多次判定一致才自动执行、否则转人工，是生产里常见的一道闸。`confidence` 是服务端对分布的
  综合指标，对 Choice 它可以由最大概率和选项数算出；不要把它直接当成“答对的概率”。
- **阈值属于应用**：0.60 只是演示值。正式上线要用自己的标注数据选阈值，并保留“不确定 → 人工”的出口。
- **选项数会改变置信度**：`confidence` 的公式里有选项数 K。给问题增加一个选项，同样的最大概率会得到更低的
  `confidence`；比较两组运行之前，先确认它们的选项集合相同。
- **进阶阅读**：三路分流（自动 / 复核 / 人工）的完整版见 [`18_基于置信度的分类.ipynb`](18_基于置信度的分类.ipynb)。"""),
]
