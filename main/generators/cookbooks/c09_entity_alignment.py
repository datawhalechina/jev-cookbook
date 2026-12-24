"""第四章 09《知识图谱实体对齐（Knowledge graph entity alignment）》：正文由 build_cookbook_notebooks.py 生成到 04_实战指南/。"""
from notebook_support import code, md

TITLE = "知识图谱实体对齐（Knowledge graph entity alignment）"
DOC = "cookbooks/entity_alignment"
FILENAME = "09_实体对齐"
STRUCTURE = [
    "| 0. 准备 | 安装库、配置客户端、连通性测试、离线示例 | — |",
    "| 1. 实体对齐 | 一道 Score 在“不同 / 相关 / 同一”三档里打分，路由由代码完成；同一次请求搭载三道字段 Noul | 4 对中文啤酒实体 |",
]
CALLS = "4 次实验请求，每对实体一次；另有 1 次连通性检查"

CELLS = [
md("""---

# 1. 知识图谱实体对齐（Entity alignment）

> 用一道 TypeSafe `Score` 判定候选实体对是**同一产品 / 交给策展人 / 保持未链接**；
> 同一次请求再搭载三道字段 `Noul`，告诉策展人两边在哪一列上对不上。

**为什么用 Score 而不是 Choice / Noul？**

- 三种结果有**有序关系**：不同 → 相关可疑 → 同一；Score 的层级天然表达这种顺序；
- 中间档（related）是关键：错误合并的代价高于漏掉一个匹配，因此需要“交给人看”的出口；
- 阈值不需要拟合——`route()` 只需把期望分**四舍五入到最近层级**。

官方原文与中文镜像：
[entity_alignment](https://docs.typesafe.ai/cookbooks/entity_alignment) ·
[中文版](https://datawhalechina.github.io/jev-cookbook/cookbooks/entity_alignment/)。"""),

md("""### 理论根基

- **防错合并优先**：不当合并会把两侧事实与外链一并污染；漏匹配只留下重复项。因此判断需要第三档，而不是硬二分类。
- **Score 的期望分**：`score` 是概率加权期望值，可能是 `1.09` 这样的小数（下面第三对实体的离线示例就是它）；`int(x + 0.5)` 取最近层级。
- **扇出几乎免费**：三道字段 Noul 与主 Score 同请求并行；仅当结果落入策展人档时，它们才被代码消费。
- **代码掌控制权**：模型只回答“这对实体作为产品如何相关”；最终动作名写在你的 `OUTCOME` 表里。"""),

md("""### 1.1 定义三档结果与路由表

`LEVELS` 是 Score 的 criteria（中文描述）；`OUTCOME` 把层级编号映射成英文动作 key，方便代码分支。"""),

code("""LEVELS = [
    "它们描述的是两个不同的产品。",
    "它们描述的是密切相关的产品，可能是同一款，也可能是变体、特别版或名称易混淆的商品。",
    "它们描述的是完全同一款产品。",
]
OUTCOME = {0: "leave unlinked", 1: "curator queue", 2: "assert sameAs"}


def route(score_value: float) -> str:
    \"\"\"整条决策规则：最近的 Score 层级决定动作。\"\"\"
    level = min(int(score_value + 0.5), len(LEVELS) - 1)
    return OUTCOME[level]"""),

md("""### 1.2 定义 4 对中文啤酒实体

覆盖四种典型情况：**同一产品**、**完全不同**、**同厂相关但风格不符**、**变体/特别版**。"""),

code("""PAIRS = [
    {
        "id": "same_product",
        "note": "同一款 IPA，两侧字段一致",
        "entity_a": {"name": "云岭精酿 · 晨雾 IPA", "brewery": "云岭精酿", "style": "美式 IPA"},
        "entity_b": {"name": "晨雾 IPA", "brewery": "云岭精酿（Kunling Brewing）", "style": "American IPA"},
    },
    {
        "id": "different",
        "note": "不同厂、不同酒款",
        "entity_a": {"name": "江城世涛", "brewery": "江城啤酒厂", "style": "帝国世涛"},
        "entity_b": {"name": "山城小麦", "brewery": "山城精酿", "style": "德式小麦"},
    },
    {
        "id": "style_mismatch",
        "note": "同厂同名系列，但风格描述冲突",
        "entity_a": {"name": "南湖淡色艾尔", "brewery": "南湖啤酒", "style": "英式淡色艾尔"},
        "entity_b": {"name": "南湖淡色艾尔", "brewery": "南湖啤酒", "style": "德式黑啤"},
    },
    {
        "id": "variant",
        "note": "同一酒款的桶陈特别版 vs 常规版",
        "entity_a": {"name": "赤兔世涛", "brewery": "赤兔精酿", "style": "帝国世涛"},
        "entity_b": {"name": "赤兔世涛 · 波本桶陈特别版", "brewery": "赤兔精酿", "style": "桶陈帝国世涛"},
    },
]
print("实体对已定义：", len(PAIRS), "对；编号：", [pair["id"] for pair in PAIRS])"""),

md("""### 1.3 定义问题：1 道 Score + 3 道 Noul

| 问题 ID | 类型 | 作用 |
|---|---|---|
| `link_state` | Score | 主决策：不同 / 相关可疑 / 同一 |
| `same_name` | Noul | 策展人提示：名称是否一致 |
| `same_brewery` | Noul | 策展人提示：酒厂是否一致 |
| `same_style` | Noul | 策展人提示：风格是否一致 |"""),

code("""QUESTIONS = {
    "link_state": Score(instructions="这两段实体描述作为产品如何相关？", criteria=LEVELS),
    "same_name": Noul(instructions="两个实体给出的啤酒名称是否相同？"),
    "same_brewery": Noul(instructions="两个实体是否来自同一家酒厂？"),
    "same_style": Noul(instructions="两个实体描述的啤酒风格是否相同？"),
}"""),

md("""### 1.4 本章离线示例数据

离线示例按**（实体对编号，两侧字段 JSON）**对应，**只在没有密钥或密钥无效时才会被用到**。
`PAIRS` 里增加一对或修改任一字段后找不到它的示例，`ts.call` 会直接说明输入与示例不匹配，不会悄悄少处理一对或复用旧答案。

Score 的期望分由三档分布算出（`fake_score`），不是手填的：第三、四对的分布分别是
`{0: .18, 1: .55, 2: .27}` 和 `{0: .15, 1: .62, 2: .23}`，期望分因此是 1.09 和 1.08。"""),

code('''def link_example(level_0, level_1, level_2, name, brewery, style):
    """一对实体的离线答案：Score 的期望分和 confidence 都由三档分布按官方公式算出。"""
    return {
        "link_state": fake_score({0: level_0, 1: level_1, 2: level_2}, LEVELS),
        "same_name": fake_noul(name),
        "same_brewery": fake_noul(brewery),
        "same_style": fake_noul(style),
    }


def _pair_key(pair_id, state):
    return (pair_id, json.dumps(state, ensure_ascii=False, sort_keys=True))


OFFLINE = {
    _pair_key("same_product", {
        "entity_a": {"name": "云岭精酿 · 晨雾 IPA", "brewery": "云岭精酿", "style": "美式 IPA"},
        "entity_b": {"name": "晨雾 IPA", "brewery": "云岭精酿（Kunling Brewing）", "style": "American IPA"},
    }): link_example(.02, .04, .94, .97, .95, .93),
    _pair_key("different", {
        "entity_a": {"name": "江城世涛", "brewery": "江城啤酒厂", "style": "帝国世涛"},
        "entity_b": {"name": "山城小麦", "brewery": "山城精酿", "style": "德式小麦"},
    }): link_example(.85, .12, .03, .08, .12, .15),
    _pair_key("style_mismatch", {
        "entity_a": {"name": "南湖淡色艾尔", "brewery": "南湖啤酒", "style": "英式淡色艾尔"},
        "entity_b": {"name": "南湖淡色艾尔", "brewery": "南湖啤酒", "style": "德式黑啤"},
    }): link_example(.18, .55, .27, .81, .90, .22),
    _pair_key("variant", {
        "entity_a": {"name": "赤兔世涛", "brewery": "赤兔精酿", "style": "帝国世涛"},
        "entity_b": {"name": "赤兔世涛 · 波本桶陈特别版", "brewery": "赤兔精酿", "style": "桶陈帝国世涛"},
    }): link_example(.15, .62, .23, .74, .96, .88),
}'''),

md("""### 1.5 逐对调用并解读

每对实体一次请求（4 问并行）。打印期望分、路由结果，以及三道字段 Noul——落入 `curator queue` 时，这些 Noul 就是策展人的排查线索。"""),

code('''for pair in PAIRS:
    state = {"entity_a": pair["entity_a"], "entity_b": pair["entity_b"]}
    # 示例按实体对的编号取：没有示例的编号会报错，不会被 zip 之类的写法悄悄跳过
    resp = ts.call(state, QUESTIONS, OFFLINE, key=_pair_key(pair["id"], state))
    link = resp.scores["link_state"]
    action = route(link.score)
    print(f"【{pair['id']}】{pair['note']}")
    print(f"  A: {pair['entity_a']['name']} / {pair['entity_a']['brewery']} / {pair['entity_a']['style']}")
    print(f"  B: {pair['entity_b']['name']} / {pair['entity_b']['brewery']} / {pair['entity_b']['style']}")
    print(f"  score={link.score:.2f}  confidence={link.confidence:.2f}  →  {action}")
    print(f"  概率分布：{link.probabilities}")
    print(f"  same_name={resp.nouls['same_name'].noul:.2f}  "
          f"same_brewery={resp.nouls['same_brewery'].noul:.2f}  "
          f"same_style={resp.nouls['same_style'].noul:.2f}")
    if action == "curator queue":
        hints = []
        if resp.nouls["same_name"].noul < 0.5:
            hints.append("名称不一致")
        if resp.nouls["same_brewery"].noul < 0.5:
            hints.append("酒厂不一致")
        if resp.nouls["same_style"].noul < 0.5:
            hints.append("风格不一致")
        print(f"  策展人提示: {', '.join(hints) if hints else '字段大多一致，请人工确认是否变体'}")
    print()'''),

md("""**观察要点**（离线示例的数值）

- `same_product` 的期望分 1.92 → `assert sameAs`；
- `different` 的期望分 0.18 → `leave unlinked`；
- `style_mismatch` 的期望分 1.09、`variant` 的期望分 1.08 → `curator queue`：前者只有“风格”一道 Noul 低于 0.5，提示风格冲突；后者三道都高于 0.5，提示“请人工确认是否变体”；
- **没有阈值要拟合**：改动决策只需改 `LEVELS` / `OUTCOME`，或调整四舍五入规则。真实运行时四对分别落在哪一档，以实际输出为准。"""),

md("""---

# 小结

| 组件 | 实验验证的行为 |
|---|---|
| Score 三档 | 期望分四舍五入 → leave unlinked / curator queue / assert sameAs |
| 字段 Noul | 同请求扇出；仅策展人档消费 |
| 中文 demo | 4 对啤酒覆盖同款、不同、风格冲突、变体 |

## 知识补充

- **组合爆炸提醒**：两两 noul 判定是 O(n²)。生产上先用规则/编码器粗筛（同类型、同首字母、向量近邻），只剩少量候选对再做语义精判。
- **图上的用法**：判完“同一实体”由代码合并节点、传播属性——知识图谱构建里 Jev 只负责最难的语义消歧一步。
- **不确定对**：概率居中的候选对进人工队列，不要硬合并（合并错误的修复成本远高于漏合并）。
- **延伸阅读**：[Entity alignment](https://docs.typesafe.ai/cookbooks/entity_alignment) ·
  [中文镜像](https://datawhalechina.github.io/jev-cookbook/cookbooks/entity_alignment/) ·
  [原语 Score](https://docs.typesafe.ai/primitives#score)"""),
]
