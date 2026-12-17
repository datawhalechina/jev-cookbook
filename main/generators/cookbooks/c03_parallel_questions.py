"""第四章 03《并行提问》：正文由 build_cookbook_notebooks.py 生成到 04_实战指南/。"""
from notebook_support import code, md

TITLE = "并行提问"
DOC = "cookbooks/parallel_questions"
FILENAME = "03_并行提问"
STRUCTURE = [
    "| 0. 准备 | 安装库、配置客户端、连通性测试、离线示例 | — |",
    "| 1. 并行提问 | 同一组问题一次请求，再逐条请求，比较答案、用量和耗时 | 一段公司公告 · 4 个问题 |",
]
CALLS = "批量 1 次 + 逐条 4 次，共 5 次实验请求；另有 1 次连通性检查"

CELLS = [
md("""### 0.6 本章离线示例数据

下面是四个问题的示例答案，**只在没有密钥或密钥无效时才会被用到**。每个分布都覆盖全部选项，
`score` 等于它的分布的期望：`0 × 0.15 + 1 × 0.70 + 2 × 0.15 = 1.00`；
`confidence` 也都从分布算出：Choice 用 `(K × p_max − 1) / (K − 1)`，Score 用官方置信度页的公式（见 0.3）。

离线示例按（**请求名、问题名、文章原文**）对应：改了 `ARTICLE` 或问题，`ts.call` 会直接说明输入与示例不匹配。"""),

code('''_ARTICLE_TEXT = "公司宣布下季度把客服、退款和安全审计流程统一到一个工作台。"

ANSWERS = {
    "about_refund": fake_noul(.81),
    "about_security": fake_noul(.74),
    "topic": fake_choice({"operations": .72, "product": .19, "policy": .09}),
    "urgency": fake_score({0: .15, 1: .70, 2: .15},
                          ["没有紧迫性", "需要近期关注", "需要立即处理"]),
}


def sample(*names):
    """取出指定几个问题的示例答案。"""
    return {name: ANSWERS[name] for name in names}


# 键是（请求名、问题名、文章原文）：改了文章或问题，ts.call 就取不到示例
OFFLINE = {
    ("批量", "", _ARTICLE_TEXT): sample("about_refund", "about_security", "topic", "urgency"),
    **{("逐条", name, _ARTICLE_TEXT): sample(name) for name in ANSWERS},
}'''),

md("""---

# 1. 并行提问

把相互独立的问题放进同一次 `system_one` 请求，再与逐条调用比较：答案是否一致、各用了多少输入 token、各花了多少时间。
批量请求的答案按 ID 返回，代码可以只消费当前分支真正需要的字段。"""),

md("""## 1.1 定义文章与问题集合"""),

code("""ARTICLE = "公司宣布下季度把客服、退款和安全审计流程统一到一个工作台。"

QUESTIONS = {
    "about_refund": Noul(instructions="这段文字是否提到退款？"),
    "about_security": Noul(instructions="这段文字是否提到安全审计？"),
    "topic": Choice(
        instructions="这段文字的主要主题是什么？",
        criteria={"product": "产品变化", "operations": "运营流程", "policy": "政策公告"},
    ),
    "urgency": Score(
        instructions="这段文字表达的紧迫程度",
        criteria=["没有紧迫性", "需要近期关注", "需要立即处理"],
    ),
}
print("state/questions 已定义：文章长度=", len(ARTICLE), "，问题数=", len(QUESTIONS))"""),

md("""## 1.2 一次请求回答全部问题"""),

code('''def usage_of(response):
    """这次请求计费的输入 token 数；离线示例没有用量，记 None，不记 0。"""
    return None if TS.offline else response.usage.input_tokens


def tokens_text(value):
    return "（离线示例没有用量）" if value is None else str(value)


OFFLINE_NOTE = "（离线示例，没有用量；耗时只是本地取字典的时间）" if TS.offline else ""


def show(name, answer):
    """一行简短的答案描述。"""
    if answer.type == "noul":
        return f"{name}: noul={answer.noul:.2f}"
    if answer.type == "choice":
        return f"{name}: choice={answer.choice}（最高概率 {max(answer.probabilities.values()):.2f}）"
    expected = sum(level * probability for level, probability in answer.probabilities.items())
    return f"{name}: score={answer.score:.2f}（分布的期望={expected:.2f}）"


batch_start = time.perf_counter()
batch = ts.call(ARTICLE, QUESTIONS, OFFLINE, key=("批量", "", ARTICLE))
batch_seconds = time.perf_counter() - batch_start
batch_tokens = usage_of(batch)
for name, answer in batch.answers.items():
    print(show(name, answer))
print(f"批量请求：1 次，输入 token {tokens_text(batch_tokens)}，耗时 {batch_seconds * 1000:.0f} ms{OFFLINE_NOTE}")'''),

md("""## 1.3 逐条调用对照"""),

code("""single_tokens, single_seconds, singles = [], 0.0, {}
for name, question in QUESTIONS.items():
    single_start = time.perf_counter()
    single = ts.call(ARTICLE, {name: question}, OFFLINE, key=("逐条", name, ARTICLE))
    single_seconds += time.perf_counter() - single_start
    single_tokens.append(usage_of(single))
    singles[name] = single.answers[name]

print(f"{'问题':16}{'批量答案':40}{'逐条答案':40}一致")
for name in QUESTIONS:
    left, right = batch.answers[name], singles[name]
    if left.type == "noul":
        same = abs(left.noul - right.noul) < 0.05
    elif left.type == "choice":
        same = left.choice == right.choice
    else:
        same = abs(left.score - right.score) < 0.10
    print(f"{name:16}{show(name, left)[len(name) + 2:]:<40}{show(name, right)[len(name) + 2:]:<40}{'是' if same else '否'}")

print(f"\\n批量：1 次请求，输入 token {tokens_text(batch_tokens)}，耗时 {batch_seconds * 1000:.0f} ms{OFFLINE_NOTE}")
# 只要有一项没有用量（离线示例），就没有合计，也不算倍数
single_total = None if any(tokens is None for tokens in single_tokens) else sum(single_tokens)
print(f"逐条：{len(QUESTIONS)} 次请求，输入 token 合计 {tokens_text(single_total)}，"
      f"耗时合计 {single_seconds * 1000:.0f} ms{OFFLINE_NOTE}")
if batch_tokens and single_total:
    print(f"逐条调用的输入 token 是批量的 {single_total / batch_tokens:.2f} 倍；"
          "每个单独的请求都要再带一遍完整的 state")"""),

md("""**观察要点**

- 并行提问不要求代码使用每个答案：一次取回独立判断，再按业务分支消费结果。
- 逐条调用时，每个请求都要带上完整的 state，输入 token 随问题数成倍增加；批量只带一遍。
  这段 state 很短，state 越长、问题越多，差距越大。具体倍数以真实运行的输出为准；离线示例没有用量，
  不能据此说省了多少，也不能说没有省。
- 批量与逐条的答案在离线示例里完全相同，因为它们取的是同一份示例。真实运行时两种问法的上下文不同，
  概率可能有小幅差异，“一致”一列按标签和数值的接近程度判断，不完全相同并不说明哪一种错。

以上是离线示例的数值；真实运行时以实际输出为准。"""),

md("""---

# 小结

一次请求可以带上多个相互独立的问题。是否合并，看的是每个请求重复发送的 state 有多少、往返有多少次，
这两项都可以在真实运行时量出来，而不是凭感觉。

## 知识补充

- **问题之间不能互相引用**：每个问题必须独立读完 state 就能回答。需要“看上一个答案再决定问什么”的场景要拆成两轮请求，
  这类做法见 [`16_层级分类.ipynb`](16_层级分类.ipynb)。
- **投机式多问**：不确定用不用得上的问题也可以先问，代码端只读取当前分支需要的答案。
  完整的例子见 [`../05_智能家居实验/01_智能家居实验.ipynb`](../05_智能家居实验/01_智能家居实验.ipynb)。
- **延迟要实测**：合并之后的延迟并不等于零。真实运行时“批量 1 次”和“逐条 N 次”的耗时都会打印在上一格。"""),
]
