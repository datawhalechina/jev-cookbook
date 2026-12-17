"""第四章 17《自动研究特征发现（Autoresearch Feature Discovery）》：正文由 build_cookbook_notebooks.py 生成到 04_实战指南/。"""
from notebook_support import code, md

TITLE = "自动研究特征发现（Autoresearch Feature Discovery）"
DOC = "cookbooks/autoresearch_feature_discovery"
FILENAME = "17_自动研究特征发现"
STRUCTURE = [
    "| 0. 准备 | 安装库、配置客户端、连通性测试、离线示例 | — |",
    "| 1. 问题即特征 | 一组 Score / Noul 的答案拼成数值表；期望分由分布算出 | 五条中文品鉴笔记 |",
    "| 2. 特征里有没有信号 | 六个强度特征的平均值与批评家分数的等级相关；不拟合任何参数 | 纯代码 |",
]
CALLS = "5 次实验请求，每条笔记一次（九个问题在同一次请求里）；另有 1 次连通性检查"

CELLS = [
md("""---

# 1. 自动研究特征发现（Autoresearch Feature Discovery）

把一段文字变成表格模型能用的数字：对每条文字问同一组问题，把答案写成列。
Jev 的答案是带概率的结构化结果，所以每一列都是数值，不会因为格式跑偏而整批作废。

真正的 autoresearch 是一个**循环**——由误差决定下一轮问什么：

```
提出问题（Propose） → 用 Jev 填表（Fill） → 训练并评估模型（Fit） → 只留下让误差下降的改动（Keep）
        ↑                                                          |
        └──────────── 看误差和特征重要性，决定增、改、删哪些问题 ──────────┘
```

本笔记**不训练模型，也不跑循环**（只有五条笔记）。只演示循环里“填表”这一步，再用一个不拟合任何参数的统计量
看看特征里有没有信号。

官方原文与中文镜像：
[autoresearch_feature_discovery](https://docs.typesafe.ai/cookbooks/autoresearch_feature_discovery) ·
[中文版](https://datawhalechina.github.io/jev-cookbook/cookbooks/autoresearch_feature_discovery/)。"""),

md("""### 理论根基

| 原语 | 写进特征表的方式（与官方相同） |
|---|---|
| `Score` | 期望分 `score` 一列，分布的标准差一列（越大说明模型在几个等级之间越拿不准） |
| `Noul` | “是”的概率 `noul` 一列 |
| `Choice` | 官方没有用 |

- **问题彼此独立**，共享同一个 `state`（笔记原文），所以一条笔记只请求一次；
- 准则要窄、可观测：“有没有写到陈年潜力”比“好不好喝”更适合当特征；
- `Score` 的 criteria 是一个非空的有序列表，下标就是分值，从 0 开始；`score` 是分布的期望，可以是小数。"""),

md("""### 1.1 定义笔记与标签

五条短笔记和对应的批评家分数（80–100 分制）。标签是为了演示手写的，不是真实数据集。"""),

code('''NOTES = [
    {
        "id": "wine_bordeaux",
        "critic": 94,
        "text": (
            "深宝石红。黑醋栗与雪松交织，烘烤橡木清晰但不盖过果味。"
            "单宁细密，酸度支撑良好，余韵悠长，有明显陈年潜力。产地波尔多左岸。"
        ),
    },
    {
        "id": "wine_riesling",
        "critic": 90,
        "text": (
            "浅禾杆黄。青苹果、白桃与一丝汽油矿物质感；酸度明亮，酒体中等偏轻。"
            "收尾干净，平衡出色。标注为摩泽尔雷司令。"
        ),
    },
    {
        "id": "coffee_ethiopian",
        "critic": 93,
        "text": (
            "浅烘耶加雪菲。茉莉与佛手柑香气突出，果酸活泼，口感如红茶般通透，"
            "余韵甜感持久。明确写到埃塞俄比亚耶加产区。"
        ),
    },
    {
        "id": "coffee_bland",
        "critic": 82,
        "text": "中烘意式拼配。气味平淡，入口偏薄，回甘短，几乎没有花果调。杯面油感一般，整体正确但容易忘记。",
    },
    {
        "id": "wine_faulty",
        "critic": 78,
        "text": (
            "色泽偏褐。明显软木塞污染气味（TCA），果香被掩盖，酸涩失衡，"
            "收尾短且带湿纸板感。产地标注尚存，但缺陷主导整段评价。"
        ),
    },
]

for note in NOTES:
    print(f"{note['id']:18} critic={note['critic']}  {note['text'][:30]}…")'''),

md("""### 1.2 定义问题集

六个强度型 `Score`（0–4 五档）加三个“有没有提到”型 `Noul`。相当于循环第一轮提出的问题。"""),

code('''INTENSITY = [
    "完全未提及",
    "略有提及、一笔带过",
    "中等程度出现",
    "强烈突出、反复描写",
    "贯穿全文、占主导",
]

FEATURE_QUESTIONS = {
    "fruit_intensity": Score(instructions="品鉴笔记中，果香/果实风味被强调到什么程度？", criteria=INTENSITY),
    "oak_or_roast": Score(instructions="笔记中橡木（酒）或烘焙度（咖啡）相关描写的强度？", criteria=INTENSITY),
    "acidity_or_brightness": Score(instructions="酸度或明亮感被描写到什么程度？", criteria=INTENSITY),
    "body_or_mouthfeel": Score(instructions="酒体/口感厚度被描写到什么程度？", criteria=INTENSITY),
    "finish_length": Score(instructions="余韵长度被描写到什么程度？", criteria=INTENSITY),
    "balance": Score(instructions="平衡感（各元素协调）被描写到什么程度？", criteria=INTENSITY),
    "mentions_fault": Noul(instructions="笔记是否提到明显缺陷（如污染、失衡、异味）？"),
    "mentions_aging": Noul(instructions="笔记是否提到陈年潜力或适饮期？"),
    "mentions_origin": Noul(instructions="笔记是否明确提到产地/产区？"),
}
SCORE_NAMES = [name for name, question in FEATURE_QUESTIONS.items() if isinstance(question, Score)]

print("Score 问题:", SCORE_NAMES)
print("Noul 问题:", [name for name in FEATURE_QUESTIONS if name not in SCORE_NAMES])'''),

md("""### 1.3 本章离线示例数据

离线示例按**笔记的编号**对应，**只在没有密钥或密钥无效时才会被用到**。
`NOTES` 里增加一条之后找不到它的示例，`ts.call` 会直接说明输入与示例不匹配。

每个 `Score` 的示例写成五个等级各占百分之几（`levels(…)`），加起来必须是 100；期望分由这份分布算出（`fake_score`），
不是另外手填的。"""),

code('''def levels(*shares: int) -> dict:
    """五个等级（0–4）各占百分之几，换成概率分布。"""
    if len(shares) != 5 or sum(shares) != 100 or min(shares) < 0:
        raise ValueError(f"需要五个非负整数并且加起来等于 100：{shares}")
    return {level: share / 100 for level, share in enumerate(shares)}


def note_example(scores: dict, fault: float, aging: float, origin: float) -> dict:
    """一条笔记的离线答案。scores 形如 {"balance": levels(1, 3, 10, 45, 41)}。"""
    answer = {name: fake_score(distribution, INTENSITY) for name, distribution in scores.items()}
    answer["mentions_fault"] = fake_noul(fault)
    answer["mentions_aging"] = fake_noul(aging)
    answer["mentions_origin"] = fake_noul(origin)
    return answer


OFFLINE = {
    "wine_bordeaux": note_example({
        "fruit_intensity": levels(0, 2, 6, 34, 58),
        "oak_or_roast": levels(3, 8, 25, 44, 20),
        "acidity_or_brightness": levels(2, 5, 18, 48, 27),
        "body_or_mouthfeel": levels(1, 4, 15, 46, 34),
        "finish_length": levels(1, 2, 8, 40, 49),
        "balance": levels(1, 3, 10, 45, 41),
    }, fault=.06, aging=.74, origin=.88),
    "wine_riesling": note_example({
        "fruit_intensity": levels(2, 8, 25, 45, 20),
        "oak_or_roast": levels(25, 45, 22, 7, 1),
        "acidity_or_brightness": levels(1, 2, 10, 42, 45),
        "body_or_mouthfeel": levels(8, 30, 42, 17, 3),
        "finish_length": levels(4, 15, 40, 33, 8),
        "balance": levels(1, 4, 15, 45, 35),
    }, fault=.05, aging=.22, origin=.84),
    "coffee_ethiopian": note_example({
        "fruit_intensity": levels(1, 2, 10, 43, 44),
        "oak_or_roast": levels(3, 12, 45, 33, 7),
        "acidity_or_brightness": levels(1, 2, 8, 40, 49),
        "body_or_mouthfeel": levels(3, 10, 40, 38, 9),
        "finish_length": levels(2, 6, 25, 47, 20),
        "balance": levels(1, 4, 14, 46, 35),
    }, fault=.03, aging=.07, origin=.95),
    "coffee_bland": note_example({
        "fruit_intensity": levels(22, 45, 25, 7, 1),
        "oak_or_roast": levels(5, 25, 45, 20, 5),
        "acidity_or_brightness": levels(35, 40, 18, 6, 1),
        "body_or_mouthfeel": levels(25, 45, 22, 7, 1),
        "finish_length": levels(45, 38, 13, 4, 0),
        "balance": levels(15, 45, 30, 9, 1),
    }, fault=.36, aging=.04, origin=.18),
    "wine_faulty": note_example({
        "fruit_intensity": levels(20, 48, 25, 6, 1),
        "oak_or_roast": levels(10, 40, 38, 11, 1),
        "acidity_or_brightness": levels(25, 50, 20, 4, 1),
        "body_or_mouthfeel": levels(15, 45, 32, 7, 1),
        "finish_length": levels(50, 38, 10, 2, 0),
        "balance": levels(45, 42, 10, 2, 1),
    }, fault=.91, aging=.09, origin=.62),
}'''),

md("""### 1.4 抽取特征表

每条笔记请求一次，九个问题在同一次请求里。`Score` 写两列：期望分和分布的标准差；`Noul` 写一列。
表按特征转置打印，每条笔记一列，九个特征全部列出。"""),

code('''def spread_of(probabilities: dict) -> float:
    """分布的标准差。"""
    mean = sum(level * probability for level, probability in probabilities.items())
    return sum(probability * (level - mean) ** 2 for level, probability in probabilities.items()) ** 0.5


table = {}   # {列名: {笔记编号: 值}}
for note in NOTES:
    resp = ts.call(note["text"], FEATURE_QUESTIONS, OFFLINE, key=note["id"])
    for name, question in FEATURE_QUESTIONS.items():
        if isinstance(question, Score):
            answer = resp.scores[name]
            table.setdefault(name, {})[note["id"]] = answer.score
            table.setdefault(name + "_spread", {})[note["id"]] = spread_of(answer.probabilities)
        else:
            table.setdefault(name, {})[note["id"]] = resp.nouls[name].noul

table = {"critic": {note["id"]: note["critic"] for note in NOTES}, **table}

width = 24
print(f"{'':{width}}" + "".join(f"{note['id']:>18}" for note in NOTES))
for name, values in table.items():
    print(f"{name:<{width}}" + "".join(f"{values[note['id']]:>18.2f}" for note in NOTES))'''),

md("""---

# 2. 特征里有没有信号

不拟合任何参数：把六个强度特征取平均，看它和批评家分数的**等级相关系数**（Spearman）——
只比较排序，不看数值差距。不设截距、不设斜率，就没有可以照着这五条笔记手调的系数。"""),

code('''def ranks(values: list) -> list:
    """名次，从 1 开始；并列时取平均名次。"""
    order = sorted(range(len(values)), key=lambda index: values[index])
    result = [0.0] * len(values)
    start = 0
    while start < len(order):
        end = start + 1
        while end < len(order) and values[order[end]] == values[order[start]]:
            end += 1
        for position in range(start, end):
            result[order[position]] = (start + 1 + end) / 2
        start = end
    return result


def rank_correlation(x: list, y: list):
    """等级相关系数：对两列名次求相关。不足两个值，或有一列全部相同时没有定义，返回 None。"""
    if len(x) < 2 or len(y) < 2:
        return None
    rank_x, rank_y = ranks(x), ranks(y)
    mean_x, mean_y = sum(rank_x) / len(rank_x), sum(rank_y) / len(rank_y)
    covariance = sum((a - mean_x) * (b - mean_y) for a, b in zip(rank_x, rank_y))
    spread_x = sum((a - mean_x) ** 2 for a in rank_x) ** 0.5
    spread_y = sum((b - mean_y) ** 2 for b in rank_y) ** 0.5
    return covariance / (spread_x * spread_y) if spread_x and spread_y else None


ids = [note["id"] for note in NOTES]
mean_score = [sum(table[name][note_id] for name in SCORE_NAMES) / len(SCORE_NAMES) for note_id in ids]
critic = [table["critic"][note_id] for note_id in ids]
fault = [table["mentions_fault"][note_id] for note_id in ids]

print(f"{'':18}{'六个强度特征的均值':>12}{'critic':>8}{'mentions_fault':>16}")
for index, note_id in enumerate(ids):
    print(f"{note_id:18}{mean_score[index]:>12.2f}{critic[index]:>8}{fault[index]:>16.2f}")

rho = rank_correlation(mean_score, critic)
UNDEFINED = "没有定义（不足两条笔记，或有一列全部相同）"
print("\\n均值与 critic 的等级相关系数：", UNDEFINED if rho is None else f"{rho:.2f}")
rho_fault = rank_correlation(fault, critic)
print("mentions_fault 与 critic 的等级相关系数：", UNDEFINED if rho_fault is None else f"{rho_fault:.2f}")'''),

md("""**观察要点**（离线示例的数值）

- 特征表一共 16 列（1 列标签、6 个期望分、6 个标准差、3 个概率），全部打印，没有被截断；
- 期望分和分布对得上。例如 `wine_bordeaux` 的 `fruit_intensity` 分布是 0%、2%、6%、34%、58%，
  期望分 = 1 × 0.02 + 2 × 0.06 + 3 × 0.34 + 4 × 0.58 = 3.48；
- 六个强度特征的均值：`wine_faulty` 1.08、`coffee_bland` 1.23、`wine_riesling` 2.38、`coffee_ethiopian` 2.86、
  `wine_bordeaux` 3.12，和 critic 的排序完全一致，等级相关系数是 1.00。`mentions_fault` 与 critic 的等级相关系数是 −0.70，
  也就是提到缺陷的概率越高，分数越低；
- **这个 1.00 不是模型能力证据**：离线示例是按标签预先构造的，排序一致是示例本身的结果。换成真实模型的答案，
  相关系数会是多少，要实际运行才知道；即使运行了，五条笔记也只能说明这几行的排序，说明不了特征的预测能力。"""),

md("""---

# 小结

| 步骤 | 本笔记 | 官方 |
|---|---|---|
| 提出问题 | 固定的 6 个 Score + 3 个 Noul | 一个 LLM 每轮提出增加、修改、删除 |
| 填表 | Jev：每条笔记一次请求 | 相同 |
| 评估 | 均值与标签的等级相关，不拟合参数 | CatBoost，5 折 × 3 次重复的 RMSE |
| 留下什么 | 不做 | 只有让误差下降超过阈值的改动才留下 |

## 知识补充

- **官方的数据**：斯坦福礼貌语料的维基百科部分，抽了 2,000 条请求，标签是五个人评分的平均值。
  其中 800 行给提案的 LLM 看例子，400 行用来评判每一项改动（提案的 LLM 看不到这 400 行），800 行最后只评一次。
- **官方的数字**（留出的 800 行；2026-11-05；提问用 `jev-1.14.0`，提案用 `claude-sonnet-5`）：

  | 做法 | RMSE | 相对“一律预测平均值” | 等级相关 |
  |---|---|---|---|
  | 一律预测平均值 | 0.788 | 1.00 | −0.095 |
  | CatBoost 直接读原文 | 0.703 | 0.89 | 0.471 |
  | 直接让 Jev 打分，再拟合一条直线 | 0.492 | 0.62 | 0.765 |
  | 16 个问题，没有循环 | 0.471 | 0.60 | 0.786 |
  | 20 个问题，循环 5 步之后 | 0.456 | 0.58 | 0.802 |

  从 16 个问题到 20 个问题，RMSE 下降 0.015，自助法得到的 95% 置信区间是 [−0.026, −0.003]。
  官方同时提醒：这只是一个数据集上的一次运行，五位评分者彼此也不一致，误差不可能降到零。
  这些是官方的数字，不是本笔记的。
- **防止泄漏**：评判一项改动用的行，提案的 LLM 不能看。针对已经看过的样本写出来的问题，在同一批样本上一定会显得很好。
- **代价随行数增长**：每一条文本都是一次请求，10 万行就是每轮 10 万次。"""),
]
