"""第四章 18《基于置信度的分类（Classification Using Confidence）》：正文由 build_cookbook_notebooks.py 生成到 04_实战指南/。"""
from notebook_support import code, md

TITLE = "基于置信度的分类（Classification Using Confidence）"
DOC = "cookbooks/classification_using_confidence"
FILENAME = "18_基于置信度的分类"
STRUCTURE = [
    "| 0. 准备 | 安装库、配置客户端、连通性测试、离线示例 | — |",
    "| 1. 小型行业树 | 4 个大类、8 个行业组；5 家公司 | 打印映射 |",
    "| 2. 一次 Choice，两个阈值 | 置信度 ≥ 0.90 报行业组；≥ 0.60 只报大类；再低送人工。回退不再请求 | 逐条分类 |",
    "| 3. 分开报告 | 细类准确率、粗类准确率、细类覆盖率、送人工比例 | 纯代码 |",
]
CALLS = "5 次实验请求，每家公司一次；另有 1 次连通性检查"

CELLS = [
md("""---

# 1. 基于置信度的分类（Classification Using Confidence）

给一家公司贴行业标签。最细的标签（行业组）有时拿不准，但它所属的大类往往仍然可信。
做法是：**一次 `Choice` 在行业组里选，然后由代码按置信度决定报到哪一级**。大类由选中的行业组查表得到，不需要第二次请求。

官方用完整的 SIC 编码（75 个行业组、10 个大类）给 60 份年报分类；这里缩到 4 个大类、8 个行业组、5 家公司，逻辑相同。
和官方不同的地方：官方只有一个阈值、两条路；这里用两个阈值、三条路，多出来的一条是**送人工**。

官方原文与中文镜像：
[classification_using_confidence](https://docs.typesafe.ai/cookbooks/classification_using_confidence) ·
[中文版](https://datawhalechina.github.io/jev-cookbook/cookbooks/classification_using_confidence/)。"""),

md("""### 理论根基

- `Choice` 返回 `choice`、`probabilities` 和 `confidence`；
- **置信度不只看赢家的概率**：赢家 0.45、亚军 0.44，和赢家 0.45、其余稀稀拉拉，是两种情形。置信度刻画的是整个分布有多集中；
- 置信度低不等于“没选出来”，而是“选了，但不该按细标签行动”；
- **大类可以由行业组查表得到**，所以退到大类不花第二次请求；分布太平的时候，连大类也不该报，交给人工。"""),

md("""### 1.1 定义大类、行业组与公司"""),

code('''DIVISIONS = {
    "finance": "金融保险",
    "tech": "信息技术",
    "health": "医药健康",
    "trade_transport": "贸易与运输",
}

# 行业组 key → (中文名, 所属大类, 描述)
GROUPS = {
    "commercial_banks": ("商业银行", "finance", "吸收存款、发放贷款的商业银行与信用合作社"),
    "securities": ("证券与资管", "finance", "证券公司、基金、资产管理与投资银行业务"),
    "insurance": ("保险", "finance", "人寿、财产及再保险等保险业务"),
    "software": ("软件与互联网服务", "tech", "软件产品、SaaS、互联网平台与信息技术服务"),
    "hardware": ("计算机硬件", "tech", "电脑、服务器、芯片与电子设备制造"),
    "pharma": ("制药", "health", "药品研发、生产与销售的制药企业"),
    "retail_stores": ("零售门店", "trade_transport", "连锁商超、百货与品牌零售门店"),
    "logistics": ("物流运输", "trade_transport", "货运、快递、仓储与第三方物流"),
}

# expected 是用来对照的答案（行业组 key）；没有唯一正确行业组的公司写 None，表示应当送人工
COMPANIES = [
    {
        "name": "江城农商银行",
        "expected": "commercial_banks",
        "blurb": "本行主要在省内吸收公众存款、发放短中长期贷款，办理国内外结算与银行卡业务，"
                 "分支机构以县域网点为主，利息净收入占总营收八成以上。",
    },
    {
        "name": "青禾制药",
        "expected": "pharma",
        "blurb": "公司从事化学药与生物药的研发、生产与销售，核心产品为抗肿瘤与代谢类处方药，"
                 "在国内医院渠道销售，并推进创新药临床试验。",
    },
    {
        "name": "云杉软件",
        "expected": "software",
        "blurb": "提供企业级 SaaS 协作套件与行业定制开发，收入以订阅费为主，客户覆盖国内中大型企业的信息化部门。",
    },
    {
        "name": "迅达物流",
        "expected": "logistics",
        "blurb": "以公路干线货运与同城配送为主，自营车队加加盟网点，同时开展仓储管理；"
                 "亦试点少量社区零售柜，但物流仍是营收主体。",
    },
    {
        "name": "瀚海控股（综合）",
        "expected": None,
        "blurb": "集团业务横跨证券承销、商业地产租赁与连锁便利店经营；近年出售了部分制造资产，"
                 "年报同时强调金融牌照与线下零售扩张，收入结构多极且波动大。",
    },
]

print(f"{len(GROUPS)} 个行业组 → {len(DIVISIONS)} 个大类\\n")
for key, (name, division, description) in GROUPS.items():
    print(f"  {key:18} {name:8} ⊂ {DIVISIONS[division]:6}  | {description}")'''),

md("""### 1.2 定义问题、两个阈值和 classify()

置信度按[置信度](https://docs.typesafe.ai/confidence)一页的公式，从分布算出来，不是赢家那一项的概率。
三个区间：不低于 `ACCEPT_GROUP`（0.90）报行业组；不低于 `ACCEPT_DIVISION`（0.60）只报大类；再低就不给标签，送人工。"""),

code('''ACCEPT_GROUP = 0.90       # 不低于它：报告行业组
ACCEPT_DIVISION = 0.60    # 不低于它：只报告大类；更低：送人工

INDUSTRY_CHOICE = Choice(
    instructions="根据公司业务描述，选择最匹配的行业组。依据其当前主要经营活动，而非计划进入的业务或历史残留业务。",
    criteria={key: f"{name}——{description}" for key, (name, _, description) in GROUPS.items()},
)


def classify(text, company_name) -> dict:
    """一次 Choice；报在哪一级由代码按置信度决定。"""
    answer = ts.call(text, {"industry_group": INDUSTRY_CHOICE}, OFFLINE, key=company_name).choices["industry_group"]
    if answer.choice not in GROUPS:
        raise ValueError(f"模型返回了选项之外的行业组：{answer.choice!r}")
    name, division, _ = GROUPS[answer.choice]
    confidence = answer.confidence
    if confidence >= ACCEPT_GROUP:
        level, label = "group", name
    elif confidence >= ACCEPT_DIVISION:
        level, label = "division", DIVISIONS[division]
    else:
        level, label = "review", "（不给标签）"
    return {
        "level": level,
        "label": label,
        "group": answer.choice,
        "division": division,
        "confidence": confidence,
        "top3": sorted(answer.probabilities.items(), key=lambda item: -item[1])[:3],
    }


print(f"ACCEPT_GROUP = {ACCEPT_GROUP}，ACCEPT_DIVISION = {ACCEPT_DIVISION}，选项数 = {len(GROUPS)}")'''),

md("""### 1.3 本章离线示例数据

离线示例按**公司名**对应，**只在没有密钥或密钥无效时才会被用到**。
`COMPANIES` 里增加一家之后找不到它的示例，`ts.call` 会直接说明输入与示例不匹配。
每个示例是覆盖全部八个选项的分布，`confidence` 按公式 `(K × p_max − 1) / (K − 1)` 从分布算出。"""),

code('''OFFLINE = {
    "江城农商银行": {"industry_group": fake_choice(spread(GROUPS, "commercial_banks", .94))},
    "青禾制药": {"industry_group": fake_choice(spread(GROUPS, "pharma", .93))},
    "云杉软件": {"industry_group": fake_choice(spread(GROUPS, "software", .92))},
    "迅达物流": {"industry_group": fake_choice(spread(GROUPS, "logistics", .67))},
    # 综合企业：概率分散在证券、零售门店、商业银行三处，赢家只有 0.28
    "瀚海控股（综合）": {"industry_group": fake_choice({
        "commercial_banks": .18, "securities": .28, "insurance": .12, "software": .05,
        "hardware": .04, "pharma": .03, "retail_stores": .20, "logistics": .10,
    })},
}'''),

md("""### 1.4 逐条分类"""),

code('''LEVEL_ZH = {"group": "行业组", "division": "大类", "review": "送人工"}
RESULTS = []
for company in COMPANIES:
    result = classify(company["blurb"], company["name"])
    result["expected"] = company["expected"]
    RESULTS.append(result)
    top = "，".join(f"{key}={probability:.2f}" for key, probability in result["top3"])
    print(f"{company['name']:10} 置信度 {result['confidence']:.2f}  {LEVEL_ZH[result['level']]:4}  {result['label']}")
    print(f"{'':10} 概率前三：{top}")'''),

md("""### 1.5 分开报告四个数

只报一个“准确率”会被覆盖率骗：只对最有把握的几家公司报细类，细类准确率很容易很高。
所以把“报得多细”和“报得多准”分开说：

- **细类准确率**：自动报到行业组的公司里，行业组答对的比例；
- **粗类准确率**：自动给出标签的公司里，大类答对的比例；
- **细类覆盖率**：自动报到行业组的公司占全部公司的比例；
- **送人工的比例**：没有得到标签的公司占多少。"""),

code('''def share(numerator: int, denominator: int) -> str:
    return f"{numerator}/{denominator} = {numerator / denominator:.0%}" if denominator else "没有定义（分母是 0）"


# 只用 1.4 已经得到的 RESULTS，不再请求模型
total = len(RESULTS)
group_level = [r for r in RESULTS if r["level"] == "group"]
labelled = [r for r in RESULTS if r["level"] != "review"]

group_right = [r for r in group_level if r["expected"] == r["group"]]
division_right = [r for r in labelled if r["expected"] is not None and GROUPS[r["expected"]][1] == r["division"]]

print("细类准确率：", share(len(group_right), len(group_level)))
print("粗类准确率：", share(len(division_right), len(labelled)))
print("细类覆盖率：", share(len(group_level), total))
print("送人工的比例：", share(total - len(labelled), total))'''),

md("""**观察要点**（离线示例的数值）

- 江城农商银行（0.93）、青禾制药（0.92）、云杉软件（0.91）过了 0.90，报到行业组；
- 迅达物流的置信度是 0.62，过了 0.60、没过 0.90，只报大类“贸易与运输”。它的行业组其实选对了，
  但置信度不够，就不把细标签交出去；
- 瀚海控股的置信度只有 0.18：赢家“证券与资管”的概率是 0.28，“零售门店”0.20，“商业银行”0.18。
  这种分布连大类都不该报，所以送人工；
- 四个数：细类准确率 3/3，粗类准确率 4/4，细类覆盖率 3/5（60%），送人工 1/5（20%）；
- **置信度不等于赢家的概率**：八个选项时，最高概率 0.67 对应置信度 0.62，0.28 对应 0.18。
  以上是离线示例数值；真实运行时各家公司的置信度以实际输出为准。"""),

md("""---

# 小结

| 置信度 | 动作 | 请求次数 |
|---|---|---|
| ≥ 0.90 | 报告行业组 | 1 次 Choice |
| 0.60 – 0.90 | 报告所属大类 | 仍是那 1 次（查表得到） |
| < 0.60 | 不给标签，送人工 | 仍是那 1 次 |

评估时分四项说：细类准确率、粗类准确率、细类覆盖率、送人工的比例。

## 知识补充

- **官方的做法**：一次 Choice，75 个行业组选项，只有一个阈值 0.9、两条路（报行业组 / 报大类）。
  官方提到，大类对你的应用来说太粗时，就在退到大类这一路上交给人工；本笔记把这一条写成了代码里的第三路。
- **官方的数字**（60 份年报，1993–2024 年，每份截取“业务”一节；2026-11-03，`jev-1.14.0`）：
  28 份过了 0.9，其中 26 份的行业组正确（93%）；32 份没过，其中 16 份的行业组其实也正确（50%）；
  如果每份都硬报行业组，60 份里对 42 份。没过的 32 份改报大类之后，正确的从 16 份变成 25 份（50% → 78%），
  一共 51 份得到了可用的标签。每一家都得到了标签：46.7% 报到行业组，53.3% 报到大类。
  官方没有报告 token 或费用。这些是官方的数字，不是本笔记的。
- **官方的提醒**：对照答案用的是公司自己申报的 SIC 编码，公司卖掉一项业务之后编码会过时；
  样本只有 60 份；0.9 这个阈值是选定的，没有调过。
- **阈值要在留出的标注数据上选**：两个分界点如果照着同一批样本来调，准确率就不可信。
- **进阶阅读**：置信度与分布的关系见 [`../02_核心概念/04_置信度.ipynb`](../02_核心概念/04_置信度.ipynb)；
  门控路由见 [`../03_架构模式/01_架构模式.ipynb`](../03_架构模式/01_架构模式.ipynb)。"""),
]
