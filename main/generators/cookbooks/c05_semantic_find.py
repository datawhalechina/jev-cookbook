"""第四章 05《逐行语义搜索》：正文由 build_cookbook_notebooks.py 生成到 04_实战指南/。"""
from notebook_support import code, md

TITLE = "逐行语义搜索"
DOC = "cookbooks/semantic_find"
FILENAME = "05_逐行语义搜索"
STRUCTURE = [
    "| 0. 准备 | 安装库、配置客户端、连通性测试、离线示例 | — |",
    "| 1. 逐行语义搜索 | 逐行判断是否回答查询，再单独判断整篇文档有没有答案 | 修改账单邮箱 · 两份文档 |",
]
CALLS = "逐行 6 次 + 整篇 2 次，共 8 次实验请求；另有 1 次连通性检查"

CELLS = [
md("""### 0.6 本章离线示例数据

离线示例按**行的原文**和**整篇文档的原文**分别对应，**只在没有密钥或密钥无效时才会被用到**。
行增减或改写之后，就找不到对应的示例，`ts.call` 会直接说明输入与示例不匹配。"""),

code('''OFFLINE_LINE = {
    "你可以在个人资料页修改姓名和头像。": {"matches": fake_noul(0.08)},
    "账单邮箱位于设置 → 通知 → 账单中，修改后会立即生效。": {"matches": fake_noul(0.94)},
    "发票下载链接会发送到当前账单邮箱。": {"matches": fake_noul(0.51)},
    "安全邮箱用于接收登录提醒，不等同于账单邮箱。": {"matches": fake_noul(0.18)},
    "登录密码每 90 天需要更换一次。": {"matches": fake_noul(0.04)},
    "两步验证可以在安全中心开启。": {"matches": fake_noul(0.06)},
}

OFFLINE_DOCUMENT = {
    "\\n".join([
        "你可以在个人资料页修改姓名和头像。",
        "账单邮箱位于设置 → 通知 → 账单中，修改后会立即生效。",
        "发票下载链接会发送到当前账单邮箱。",
        "安全邮箱用于接收登录提醒，不等同于账单邮箱。",
    ]): {"answer_exists": fake_noul(0.93)},
    "\\n".join([
        "登录密码每 90 天需要更换一次。",
        "两步验证可以在安全中心开启。",
    ]): {"answer_exists": fake_noul(0.07)},
}
# 空文档没有示例：search() 遇到空文档时不发请求，直接返回空结果'''),

md("""---

# 1. 逐行语义搜索

把文档拆成行，逐行判断这一行是否回答查询；再对整篇文档单独问一次“里面到底有没有答案”。
这是两个不同的判断：逐行看的是“这一行有多像答案”，整篇看的是“答案存在与否”。两步都由代码合成结果，
空结果和弱匹配得以分开处理。

## 1.1 定义查询和两份文档

第一份文档里有一行直接回答；第二份文档讲的都是账号安全的别的事情，不回答查询。"""),

code("""QUERY = "如何修改账单邮箱？"

DOC_WITH_ANSWER = [
    "你可以在个人资料页修改姓名和头像。",
    "账单邮箱位于设置 → 通知 → 账单中，修改后会立即生效。",
    "发票下载链接会发送到当前账单邮箱。",
    "安全邮箱用于接收登录提醒，不等同于账单邮箱。",
]
DOC_WITHOUT_ANSWER = [
    "登录密码每 90 天需要更换一次。",
    "两步验证可以在安全中心开启。",
]

for name, lines in (("含答案", DOC_WITH_ANSWER), ("不含答案", DOC_WITHOUT_ANSWER)):
    print(f"文档（{name}）：{len(lines)} 行")
    for line in lines:
        print("   ", line)"""),

md("""## 1.2 定义两类问题与搜索函数

逐行判断只拿“查询 + 这一行”；整篇判断拿“查询 + 整份文档”。合成规则写在代码里：

1. 文档为空：直接返回空结果，不发任何请求；
2. 整篇判断为“没有答案”：返回空结果，即使某一行的得分不算低；
3. 整篇判断为“有答案”，且最好的一行过了阈值：返回这一行；
4. 整篇判断为“有答案”，却没有一行过阈值：说明两次判断不一致，转人工或扩大搜索。"""),

code('''LINE_QUESTION = {"matches": Noul(instructions="这一行是否直接回答查询？")}
DOCUMENT_QUESTION = {"answer_exists": Noul(instructions="这份文档里是否有可以直接回答查询的内容？")}
THRESHOLD = 0.50


def search(query, lines):
    if not lines:
        return {"document": "", "exists": None, "best": None, "result": "文档为空：返回空结果"}

    matches = []
    for line in lines:
        response = ts.call({"query": query, "line": line}, LINE_QUESTION, OFFLINE_LINE, key=line)
        matches.append((response.nouls["matches"].noul, line))

    document = "\\n".join(lines)
    response = ts.call({"query": query, "document": document}, DOCUMENT_QUESTION, OFFLINE_DOCUMENT, key=document)
    exists = response.nouls["answer_exists"].noul

    best_probability, best_line = max(matches)
    if exists < THRESHOLD:
        result = "整篇判断为没有答案：返回空结果"
    elif best_probability >= THRESHOLD:
        result = f"最佳匹配：{best_line}"
    else:
        result = "整篇判断为有答案，却没有一行过阈值：两次判断不一致，转人工或扩大搜索"
    return {"document": document, "exists": exists, "best": (best_probability, best_line), "result": result}'''),

md("""## 1.3 运行：含答案、不含答案、空文档"""),

code('''for name, lines in (("含答案", DOC_WITH_ANSWER), ("不含答案", DOC_WITHOUT_ANSWER), ("空文档", [])):
    found = search(QUERY, lines)
    print(f"=== 文档（{name}）===")
    best = "无" if found["best"] is None else f"{found['best'][1]}（{found['best'][0]:.2f}）"
    exists = "未请求" if found["exists"] is None else f"{found['exists']:.2f}"
    print(f"  整篇「有答案」的概率：{exists}")
    print(f"  逐行得分最高的一行：{best}")
    print(f"  结果：{found['result']}\\n")'''),

md("""**观察要点**

- 含答案的文档：整篇判断和最高一行都过了阈值，返回那一行。
- 不含答案的文档：整篇判断的概率很低，返回空结果。只有逐行得分时总会有一行排第一，必须另有一个判断来说“其实没有答案”。
- 空文档不发请求，由代码直接给出空结果。
- 两个判断可能不一致（规则 4）。离线示例没有造这种情形；真实运行里出现时，不要擅自取其中之一。

以上是离线示例的数值；真实运行时以实际输出为准。"""),

md("""---

# 小结

“哪一行最像答案”和“文档里有没有答案”是两个问题，分开问才能给出可靠的空结果。逐行调用每个候选一次请求，
文档越长请求越多。

## 知识补充

- **官方的做法只要一次请求**：给每行编一个 ID，用一道 `Choice` 在这些 ID 里选最回答查询的行，再在同一次请求里
  用一道 `Noul` 判断文档是否包含答案。`Choice` 的概率总和恒为 1，即使没有任何一行回答查询，也会有一行排第一，
  所以“是否存在答案”必须单独问。见[官方原文](https://docs.typesafe.ai/cookbooks/semantic_find)。
- **空结果是合法答案**：全部低于阈值时要显式返回“没找到”，不要硬返回得分最高的那一行。
- **省请求的办法**：先用代码过滤明显无关的行（长度、关键词、类型），剩下的才逐行提问。
  排序版见 [`04_重排序.ipynb`](04_重排序.ipynb)，过滤版见 [`10_RAG段落分类.ipynb`](10_RAG段落分类.ipynb)。"""),
]
