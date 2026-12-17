"""第四章 11《引用核查（Double-checking citations）》：正文由 build_cookbook_notebooks.py 生成到 04_实战指南/。"""
from notebook_support import code, md

TITLE = "引用核查（Double-checking citations）"
DOC = "cookbooks/citation_check"
FILENAME = "11_引用核查"
STRUCTURE = [
    "| 0. 准备 | 安装库、配置客户端、连通性测试、离线示例 | — |",
    "| 1. 核对引用 | 字符串匹配找出引文所在的小节 → 每个小节一道 Choice → 置信度门控 | 短中文源文档 · 5 条引用 |",
]
CALLS = "4 次实验请求（引文缺失的那条不请求），每条引用一次；另有 1 次连通性检查"

CELLS = [
md("""---

# 1. 核对引用（Double-checking citations）

> 先用字符串匹配确认引文是否出现在源文档里；缺失则直接标 `fabricated`，不调模型。
> 幸存的引用只把**引文所在的小节**交给 `Choice`，判断小节与论断的关系；置信度门控决定结论是自动生效还是转人工。

**流水线**

1. 引文不在源文档 → `fabricated`（不调模型），结论是“引用不成立”；
2. 否则只把引文所在的小节交给 Choice：`supports` / `contradicts` / `says_nothing` → `verified` / `contradicted` / `unsupported`；
3. 处置：置信度 < 0.8 → 转人工；`contradicted` 无论置信度多高都转人工（本笔记的规定，见 1.3）。

**为什么只看引文所在的小节？** 一条引用说的是“这句话支持这个论断”。把整篇文档发给模型，别的小节里恰好谈到论断的内容也会被算进来，
回答的就不再是这条引用成不成立。下面的 `unsupported_ok` 就是这样：它的论断是“会话默认 7 天”，引文却摘自“两步验证”一节；
文档里另有一节写着“默认登录会话为 30 天”，但那一节不是这条引用指向的地方。

官方原文与中文镜像：
[citation_check](https://docs.typesafe.ai/cookbooks/citation_check) ·
[中文版](https://datawhalechina.github.io/jev-cookbook/cookbooks/citation_check/)。"""),

md("""### 理论根基

- **确定性工作留给代码**：引文是否逐字出现在源文档里，是字符串问题，不该花模型钱。
- **只发引文所在的小节**：字符串匹配不仅回答“在不在”，还回答“在哪”；那一小节才是模型要读的文本。
- **Choice 回答关系，不回答“真假”结算**：关系是 `supports` / `contradicts` / `says_nothing`，结论名写在 `RELATION_TO_VERDICT` 里。
- **置信度是第二决策轴**：低置信度表示分布平坦——即使有获胜选项，也不该自动放行。
- **引文存在 ≠ 支持论断**：`unsupported` 常见于“引文真实，但所在的小节压根没谈这件事”。"""),

md("""### 1.1 定义短中文源文档与 5 条引用

源文档按空行分成小节。5 条引用覆盖：`verified`（引文出现在两个小节里）、`fabricated`、`contradicted`、`unsupported`、
以及置信度不足、需要人工确认的一条。"""),

code('''SOURCE = """产品账号安全说明（节选）

重置密码：用户可在登录页点击「忘记密码」，通过已绑定手机号收取短信验证码后设置新密码。
未绑定邮箱时，同样使用短信通道，不要求邮箱。

密码规则：新密码长度至少 8 位，需同时包含字母与数字。系统不会强制要求特殊符号。

会话时长：默认登录会话为 30 天；用户可在安全设置中提前退出所有设备。

两步验证：开启后，登录除密码外还需短信或认证器验证码。本节不描述密码重置步骤。

常见问题：没有邮箱也能重置密码吗？能。未绑定邮箱时，同样使用短信通道，不要求邮箱。
"""

CITATIONS = [
    {
        "id": "verified_ok",
        "claim": "未绑定邮箱的用户可以通过手机短信重置密码。",
        "quote": "未绑定邮箱时，同样使用短信通道，不要求邮箱。",
    },
    {
        "id": "fabricated",
        "claim": "官方建议把初始密码设为 admin123。",
        "quote": "官方建议把初始密码设为 admin123。",
    },
    {
        "id": "contradicted_ok",
        "claim": "系统强制要求密码必须包含特殊符号。",
        "quote": "系统不会强制要求特殊符号。",
    },
    {
        "id": "unsupported_ok",
        "claim": "会话时长默认是 7 天。",
        "quote": "开启后，登录除密码外还需短信或认证器验证码。",
    },
    {
        "id": "low_conf",
        "claim": "登录会话默认保持 30 天，重置密码后会自动延长。",
        "quote": "默认登录会话为 30 天",
    },
]

print(f"源文档字符数: {len(SOURCE)}")
print(f"引用条数: {len(CITATIONS)}")
for c in CITATIONS:
    print(f"  {c['id']:<18} {c['claim']}")'''),

md("""### 1.2 字符串匹配：找出引文所在的小节

`locate()` 返回**包含这条引文的小节列表**，按出现顺序。引文不在源文档里，或者引文是空的，返回空列表。
同一段话在文档里出现两次时，列表里就有两个小节。"""),

code('''import re


def normalize(text: str) -> str:
    """折叠空白，便于跨行匹配。"""
    return re.sub(r"\\s+", " ", text).strip()


def sections_of(source: str) -> list[str]:
    """按空行把源文档切成小节。"""
    return [block.strip() for block in re.split(r"\\n\\s*\\n", source) if block.strip()]


def locate(source: str, citation: dict) -> list[str]:
    """包含这条引文的小节（按出现顺序）；引文缺失或为空时返回空列表。"""
    needle = normalize(citation["quote"])
    if not needle:
        return []
    return [section for section in sections_of(source) if needle in normalize(section)]


for c in CITATIONS:
    found = locate(SOURCE, c)
    print(f"{c['id']:<18} {'found' if found else 'missing':<8} 出现在 {len(found)} 个小节")'''),

md("""### 1.3 定义关系选项、结论与处置规则

| Choice 的选项 | 结论 |
|---|---|
| `supports` | `verified` |
| `contradicts` | `contradicted` |
| `says_nothing` | `unsupported` |

处置有三种：`accept`（自动采纳“引用成立”）、`reject`（自动采纳“引用不成立”）、`review`（转人工）。"""),

code('''RELATIONS = {
    "supports": "小节陈述了该论断，或直接蕴含它为真",
    "contradicts": "小节陈述了与论断相反的内容，或蕴含它为假",
    "says_nothing": "小节无论从哪一方都未涉及论断所断言的内容",
}
RELATION_TO_VERDICT = {"supports": "verified", "contradicts": "contradicted", "says_nothing": "unsupported"}
# 同一条引文出现在多个小节时，有小节反驳就是反驳，其次看有没有小节支持，都没有就是未涉及
RELATION_ORDER = ("contradicts", "supports", "says_nothing")
AUTO_ACCEPT = 0.8


def action_for(verdict: str, confidence) -> str:
    """置信度低于 AUTO_ACCEPT 一律转人工；contradicted 无论置信度多高都转人工（本笔记的规定，官方没有这一条）。"""
    if confidence is None:              # fabricated：代码结案，没有调用模型
        return "reject"
    if verdict == "contradicted" or confidence < AUTO_ACCEPT:
        return "review"
    return "accept" if verdict == "verified" else "reject"'''),

md("""### 1.4 本章离线示例数据

离线示例按**引用的编号**对应，**只在没有密钥或密钥无效时才会被用到**。
一条引文出现在几个小节，示例里就有几个答案（`relation_0`、`relation_1`…），与 `locate()` 返回的小节顺序对应。
`CITATIONS` 里增加一条之后找不到它的示例，`ts.call` 会直接说明输入与示例不匹配；`fabricated` 不请求模型，所以没有示例。"""),

code('''def relation_example(supports, contradicts, says_nothing):
    return fake_choice({"supports": supports, "contradicts": contradicts, "says_nothing": says_nothing})


OFFLINE = {
    #               支持   反驳   未涉及
    "verified_ok": {"relation_0": relation_example(.93, .04, .03),   # 「重置密码」一节
                    "relation_1": relation_example(.90, .04, .06)},  # 「常见问题」一节
    "contradicted_ok": {"relation_0": relation_example(.02, .96, .02)},
    "unsupported_ok": {"relation_0": relation_example(.06, .06, .88)},
    "low_conf": {"relation_0": relation_example(.40, .06, .54)},
}'''),

md("""### 1.5 定义 check_citation()

把字符串匹配、Choice 和处置规则收成一个函数。引文出现在几个小节，就在同一次请求里问几个问题。"""),

code('''def combine(answers):
    """把同一条引文在各个小节的答案并成一个结论。置信度取同一种关系里最低的那个。"""
    unknown = [answer.choice for answer in answers if answer.choice not in RELATION_TO_VERDICT]
    if unknown:
        raise ValueError(f"模型返回了未登记的选项：{unknown}")
    relation = next(name for name in RELATION_ORDER if any(answer.choice == name for answer in answers))
    return relation, min(answer.confidence for answer in answers if answer.choice == relation)


def check_citation(source: str, citation: dict) -> dict:
    found = locate(source, citation)
    if not found:
        return {"id": citation["id"], "sent": [], "relations": [], "confidence": None,
                "verdict": "fabricated", "action": action_for("fabricated", None)}

    questions = {
        f"relation_{index}": Choice(instructions=f"id 为 section_{index} 的小节与论断的关系如何？", criteria=RELATIONS)
        for index in range(len(found))
    }
    # 发给模型的只有引文所在的小节，不是整篇文档
    state = {"claim": citation["claim"], "quote": citation["quote"],
             "sections": [{"id": f"section_{index}", "text": section} for index, section in enumerate(found)]}
    # 示例按引用的编号取：新增一条引用之后没有它的示例，ts.call 会报告缺少的答案，而不是抛 KeyError
    resp = ts.call(state, questions, OFFLINE, key=citation["id"])
    answers = [resp.choices[f"relation_{index}"] for index in range(len(found))]
    relation, confidence = combine(answers)
    verdict = RELATION_TO_VERDICT[relation]
    return {"id": citation["id"], "sent": found, "relations": [answer.choice for answer in answers],
            "confidence": confidence, "verdict": verdict, "action": action_for(verdict, confidence)}'''),

md("""### 1.6 运行全部引用检查"""),

code('''results = [check_citation(SOURCE, c) for c in CITATIONS]

print(f"{'id':<18}{'小节':>4}  {'relation':<24}{'conf':>5}  {'verdict':<13}{'action':>7}")
for r in results:
    conf = "-" if r["confidence"] is None else f"{r['confidence']:.2f}"
    print(f"{r['id']:<18}{len(r['sent']):>4}  {', '.join(r['relations']) or '-':<24}{conf:>5}  "
          f"{r['verdict']:<13}{r['action']:>7}")

shown = next((r for r in results if r["id"] == "unsupported_ok"), None)
if shown is not None:
    print(f"\\n{shown['id']} 发给模型的小节（{len(shown['sent'])} 个）：")
    for section in shown["sent"]:
        print("  ", section)
    print("论断谈的是会话时长；“默认登录会话为 30 天”写在另一个小节里，那个小节没有发给模型。")'''),

md("""**观察要点**（离线示例的数值）

- `fabricated`：引文不在源文档，字符串匹配就结案，不请求模型 → `reject`；
- `verified_ok`：引文出现在两个小节（「重置密码」「常见问题」），一次请求里问了两个 Choice。两个小节都判 `supports`，
  置信度取较低的一个 0.85 → `accept`；
- `contradicted_ok`：引文真实，但所在小节的内容否定论断 → `contradicted`，置信度 0.94 也照旧转人工；
- `unsupported_ok`：引文真实，但所在的「两步验证」一节没有谈会话时长 → `unsupported`，置信度 0.82 → `reject`。
  发给模型的只有这一节；
- `low_conf`：分布很平（未涉及 0.54、支持 0.40），置信度只有 0.31 → `review`。真实运行时各条引用落在哪一类，以实际输出为准。"""),

md("""---

# 小结

| 步骤 | 结果 |
|---|---|
| 引文缺失或为空 | `fabricated`，不调模型 → `reject` |
| supports / contradicts / says_nothing | `verified` / `contradicted` / `unsupported` |
| 置信度 < 0.8，或结论是 `contradicted` | `review` |

## 知识补充

- **分层核查**：先用字符串匹配抓“捏造引文”（确定性、零成本），语义判定只留给“引文存在但意思被曲解”的难例——
  代码能查的绝不问模型。
- **结构化审计**：每条引用输出四种结论之一（`verified` / `contradicted` / `unsupported` / `fabricated`）和三种处置之一
  （`accept` / `reject` / `review`），可以直接进报表。
- **和官方的两处差别**：官方每条引用只取一个小节；`contradicted` 在置信度达标时自动生效。本笔记让一条引文出现在多个小节时每个小节各问一次，
  并把 `contradicted` 一律转人工——这两条是本笔记的规定。官方在自己的材料上（58,365 字符、45 小节、8 条引用）的结果是：
  4 条 `verified`（置信度不低于 0.98）、1 条 `fabricated`（没有调用模型）、1 条 `contradicted`（1.00）、
  2 条 `unsupported`（0.97 自动生效，0.56 转人工），2026-11-03，`jev-1.14.0`。这些是官方的数字，不是本笔记的。
- **同类**：[`12_LLM防护栏.ipynb`](12_LLM防护栏.ipynb) 是同一思路用在输出合规上。"""),
]
