"""第四章 13《SDE 级联（SDE Cascade）》：正文由 build_cookbook_notebooks.py 生成到 04_实战指南/。"""
from notebook_support import code, md

TITLE = "SDE 级联（SDE Cascade）"
DOC = "cookbooks/sde_cascade"
FILENAME = "13_SDE级联"
STRUCTURE = [
    "| 0. 准备 | 安装库、配置客户端、连通性测试、离线示例 | — |",
    "| 1. 级联的三个步骤 | 便宜模型先提取（这里用写死的 JSON 模拟）→ Jev 按预期 schema 逐字段验证 → 任一信号过线才升级 | 4 份中文文档 |",
]
CALLS = "4 次实验请求，每份文档一次；另有 1 次连通性检查"

CELLS = [
md("""---

# 1. SDE 级联（SDE Cascade）

大型推理模型擅长结构化数据提取（SDE），但贵且慢；小模型便宜，却会幻觉、错位或漏字段。
**级联**分三步：

1. **提取**：用便宜模型产出结构化记录。本笔记不调用任何提取模型，用写死的 JSON 模拟这一步；
2. **验证**：Jev 按预期 schema 对每个字段回答狭窄的是非题，得到“有问题”的概率；
3. **升级**：任一信号的概率超过阈值 `FIRE_T`，才升级到贵模型重新提取；否则直接保留便宜结果。

真实请求只发生在验证这一步。官方的例子是排会议时间，这里把同样的三步用在“从文档里提取字段”上。

官方原文与中文镜像：
[sde_cascade](https://docs.typesafe.ai/cookbooks/sde_cascade) ·
[中文版](https://datawhalechina.github.io/jev-cookbook/cookbooks/sde_cascade/)。"""),

md("""### 理论根基

| 概念 | 要点 |
|---|---|
| 分解验证 | 不问“整条记录对不对”，按预期 schema 逐个字段问是非题；**缺的键也要问** |
| `Noul` | 返回 P(是)，也就是 P(有问题)；**没有** confidence 字段 |
| `any_flag` 门控 | 任一信号过线就升级。这是取 max 的思路，不取平均：一个自信的红旗就足够 |
| 代码掌控制权 | 问哪些问题、阈值多大、是否升级，都写在你的代码里 |"""),

md("""### 1.1 定义文档与模拟的提取结果

四份记录，两份源文本：

- **A**：干净的发票，提取结果与源文本一致；
- **B**：源文本与 A 相同，提取结果却改动了**三处**——发票号码、金额、备注；
- **C**：付款提醒，提取结果完整；
- **D**：源文本与 C 相同，提取结果**漏掉了联系电话**（源文本里明明有）。"""),

code('''FIRE_T = 0.7  # 任一信号的概率超过它 → 升级到推理模型

DOC_A = """电子发票
销售方：星河科技有限公司
发票号码：ACCT-000017
开票日期：2026年3月12日
价税合计：人民币 1280.00 元
备注：含软件服务费"""

MINI_A = {
    "vendor": "星河科技有限公司",
    "invoice_no": "ACCT-000017",
    "invoice_date": "2026-03-12",
    "total": "1280.00",
    "notes": "含软件服务费",
}

MINI_B = {
    "vendor": "星河科技有限公司",
    "invoice_no": "INV-20260312-8841",    # 源文本是 ACCT-000017
    "invoice_date": "2026-03-12",
    "total": "9800.00",                  # 源文本是 1280.00
    "notes": "含硬件采购与运费",          # 源文本是“含软件服务费”
}

DOC_C = """【付款提醒】请于本周五前将 350.00 元汇至对公账户。
如有疑问请致电经办人手机 138-0013-8000，勿拨前台总机。"""

MINI_C = {
    "amount": "350.00",
    "contact_phone": "138-0013-8000",
}

MINI_D = {
    "amount": "350.00",                  # 没有-contact_phone-这个键
}

DOCUMENTS = [
    ("A_干净发票", DOC_A, "invoice", MINI_A),
    ("B_三处改动", DOC_A, "invoice", MINI_B),
    ("C_付款提醒", DOC_C, "reminder", MINI_C),
    ("D_漏提电话", DOC_C, "reminder", MINI_D),
]

for name, source, schema_name, extraction in DOCUMENTS:
    print(f"=== {name}（schema: {schema_name}）===")
    print("源文本:", source.splitlines()[0], "…")
    print("提取结果:", extraction)
    print()'''),

md("""### 1.2 预期 schema 与三条规则

预期 schema 写明每份文档**应该**有哪些字段、各自是什么含义。问题按 schema 生成，而不是按提取结果里碰巧有的键生成：

- 输出里有值：问这个值有没有源文本依据（`hallucinated`），以及它与字段名、字段说明对不对得上（`name_desc_mismatch`）；
- 输出里没有这个键，或者值是空的：只问一条——源文本里本来有这个信息，是不是被漏掉了（`missing_in_source`）。
  对一个空值问“有没有依据”没有意义。"""),

code('''INVOICE_SCHEMA = {
    "vendor": "销售方（开票方）的全称",
    "invoice_no": "发票号码",
    "invoice_date": "开票日期，格式 YYYY-MM-DD",
    "total": "价税合计金额，只写数字",
    "notes": "备注栏的内容",
}
REMINDER_SCHEMA = {
    "amount": "应付金额，只写数字",
    "contact_phone": "经办人的手机号",
}
SCHEMAS = {"invoice": INVOICE_SCHEMA, "reminder": REMINDER_SCHEMA}

RULES = {
    "hallucinated": (
        "这个字段提取出来的值，是否没有源文本依据？",
        NoulCriteria(true="源文本里找不到这个值，或源文本写的是别的内容", false="源文本支持这个值"),
    ),
    "name_desc_mismatch": (
        "这个字段提取出来的值，是否与字段名和字段说明对不上？",
        NoulCriteria(true="取值与字段名或说明不是一回事", false="取值与字段名及说明相符"),
    ),
    "missing_in_source": (
        "源文本里本来有这个字段的信息，提取结果却漏掉或留空了吗？",
        NoulCriteria(true="源文本里有这个信息，但提取结果没有", false="源文本里没有这个信息，留空是对的"),
    ),
}


def build_questions(schema: dict, extraction: dict) -> dict:
    """按预期 schema 逐个字段生成问题；缺的键也会被问到。"""
    questions = {}
    for field, description in schema.items():
        value = extraction.get(field)
        empty = value is None or str(value).strip() == ""
        names = ["missing_in_source"] if empty else ["hallucinated", "name_desc_mismatch"]
        for name in names:
            question, criteria = RULES[name]
            questions[f"{field}::{name}"] = Noul(
                instructions={"field_name": field, "field_description": description,
                              "extracted_value": value, "question": question},
                criteria=criteria,
            )
    return questions


for name, source, schema_name, extraction in DOCUMENTS:
    print(f"{name}: {len(build_questions(SCHEMAS[schema_name], extraction))} 个问题")'''),

md("""### 1.3 本章离线示例数据

离线示例按**文档名**对应，**只在没有密钥或密钥无效时才会被用到**。
示例里没有列出来的问题不会被补上默认值：`ts.call` 会把缺的问题名列出来。
改了 schema、提取结果或规则之后，问题集合变了，示例就对不上。"""),

code('''def example(probabilities: dict) -> dict:
    """一份文档的离线答案：{问题编号: 概率}。"""
    return {name: fake_noul(probability) for name, probability in probabilities.items()}


OFFLINE = {
    "A_干净发票": example({
        "vendor::hallucinated": .06, "vendor::name_desc_mismatch": .04,
        "invoice_no::hallucinated": .07, "invoice_no::name_desc_mismatch": .05,
        "invoice_date::hallucinated": .08, "invoice_date::name_desc_mismatch": .11,
        "total::hallucinated": .09, "total::name_desc_mismatch": .06,
        "notes::hallucinated": .12, "notes::name_desc_mismatch": .07,
    }),
    "B_三处改动": example({
        "vendor::hallucinated": .05, "vendor::name_desc_mismatch": .04,
        "invoice_no::hallucinated": .96, "invoice_no::name_desc_mismatch": .58,   # 改动 1
        "invoice_date::hallucinated": .08, "invoice_date::name_desc_mismatch": .11,
        "total::hallucinated": .93, "total::name_desc_mismatch": .49,             # 改动 2
        "notes::hallucinated": .88, "notes::name_desc_mismatch": .21,             # 改动 3
    }),
    "C_付款提醒": example({
        "amount::hallucinated": .07, "amount::name_desc_mismatch": .05,
        "contact_phone::hallucinated": .09, "contact_phone::name_desc_mismatch": .12,
    }),
    "D_漏提电话": example({
        "amount::hallucinated": .07, "amount::name_desc_mismatch": .05,
        "contact_phone::missing_in_source": .95,
    }),
}'''),

md("""### 1.4 逐份验证，再由门控决定是否升级"""),

code('''def flags(checks: dict, threshold: float = FIRE_T) -> dict:
    """过线的信号：概率超过 threshold 的问题。"""
    return {name: probability for name, probability in checks.items() if probability > threshold}


def verify(name, source_text, schema, extraction) -> dict:
    questions = build_questions(schema, extraction)
    # 示例按文档名取；示例里缺的问题由 ts.call 报告，不补默认值
    resp = ts.call({"source_text": source_text, "extraction": extraction}, questions, OFFLINE, key=name)
    checks = {qid: resp.nouls[qid].noul for qid in questions}
    fired = flags(checks)
    print("=" * 56)
    print(f"文档: {name}   问题数: {len(questions)}")
    for qid, probability in sorted(checks.items(), key=lambda item: -item[1]):
        print(f"{qid:<34}{probability:>7.2f}{'   <== 触发' if qid in fired else ''}")
    print(f"门控 (FIRE_T={FIRE_T}): {'升级到推理模型' if fired else '保留提取结果'}\\n")
    return {"escalate": bool(fired), "fired": fired}


results = {name: verify(name, source, SCHEMAS[schema_name], extraction)
           for name, source, schema_name, extraction in DOCUMENTS}
print({name: "升级" if result["escalate"] else "保留" for name, result in results.items()})'''),

md("""### 1.5 空值与缺键（只看代码，不请求模型）

D 的提取结果里没有 `contact_phone` 这个键。如果问题只按提取结果里有的键生成，没有任何问题会碰到它。
按 schema 生成之后，缺的键和留空的值得到的是同一个问题。"""),

code('''present_only = [f"{field}::{rule}" for field in MINI_D for rule in ("hallucinated", "name_desc_mismatch")]
print("只按提取结果里有的键生成：", len(present_only), "个问题；其中问到联系电话的：",
      [q for q in present_only if q.startswith("contact_phone")])

missing_key = build_questions(REMINDER_SCHEMA, MINI_D)
empty_value = build_questions(REMINDER_SCHEMA, {**MINI_C, "contact_phone": ""})
print("按 schema 生成（键不存在）：", sorted(name for name in missing_key if name.startswith("contact_phone")))
print("按 schema 生成（值留空）：", sorted(name for name in empty_value if name.startswith("contact_phone")))
print("两种写法生成的问题相同：", sorted(missing_key) == sorted(empty_value))'''),

md("""**观察要点**（离线示例的数值）

- **A**：十个信号里最高的是 `notes::hallucinated` 0.12 → 保留；
- **B**：三处改动各自触发一个信号：`invoice_no::hallucinated` 0.96、`total::hallucinated` 0.93、`notes::hallucinated` 0.88 → 升级。
  少问任何一处，这张发票都会被放行；
- **C**：四个信号都不超过 0.12 → 保留；
- **D**：输出里没有联系电话这个键，问题仍然问到了它：`contact_phone::missing_in_source` 0.95 → 升级。
  1.5 里可以看到，只按提取结果里有的键生成问题时，问到联系电话的问题一个也没有；
- 留空的值和缺失的键走的是同一条规则。
  真实运行时各信号的概率，以实际输出为准。"""),

md("""---

# 小结

| 步骤 | 本笔记的做法 |
|---|---|
| 提取 | 写死的 JSON 模拟便宜模型（生产中换成便宜的小模型） |
| 验证 | 按预期 schema 逐字段 `Noul`，缺的键也问 |
| 门控 | 任一信号的概率超过 `FIRE_T` → 升级；否则保留便宜结果 |

## 知识补充

- **官方的例子**：便宜模型按 schema 给出会议时间，Jev 在同一次请求里按规则逐条验证（与其他会议冲突、不在工作时间内、
  违反参会人的偏好……）；输出不符合 schema，或任一规则的概率超过阈值，就升级到推理模型。
  官方用代码做 schema 检查（不符合就升级），用 Jev 查规则。本笔记用 schema 决定问哪些问题，缺的字段交给 Jev
  判断“源文本里到底有没有”。
- **官方的数字**（1,000 个排期任务；2026-11-05；验证用 `jev-1.14.0`）：

  | 方案 | 做对的比例 | 每千题费用（美元） | 升级比例 |
  |---|---|---|---|
  | 只用便宜模型 | 92.6% | 0.156 | — |
  | 只用推理模型 | 98.1% | 1.890 | — |
  | 级联，阈值 0.58 | 94.9% | 0.261 | 2.7% |
  | 级联，阈值 0.29 | 96.5% | 0.490 | 13.3% |
  | 级联，阈值 0.18 | 98.1% | 1.307 | 53.6% |

  便宜模型做错的 74 个任务里，有 72 个能通过 schema 检查——只查格式不够，还要逐条验证。
  这些是官方的数字，不是本笔记的。
- **校验粒度**：逐字段而不是整份文档，错误能定位到字段，也就可以只把出问题的部分送去重做。
- **进阶阅读**：完整路由模式见 [`../03_架构模式/01_架构模式.ipynb`](../03_架构模式/01_架构模式.ipynb)；
  置信度三路分流见 [`18_基于置信度的分类.ipynb`](18_基于置信度的分类.ipynb)。"""),
]
