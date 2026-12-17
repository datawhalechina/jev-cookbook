"""第四章 06《结构恢复》：正文由 build_cookbook_notebooks.py 生成到 04_实战指南/。"""
from notebook_support import code, md

TITLE = "结构恢复"
DOC = "cookbooks/autoformat"
FILENAME = "06_结构恢复"
STRUCTURE = [
    "| 0. 准备 | 安装库、配置客户端、连通性测试、离线示例 | — |",
    "| 1. 结构恢复 | 判断每对相邻两行之间的换行是否切开了同一句，再由代码拼接 | 5 行丢失了格式的说明文字 |",
]
CALLS = "1 次实验请求，所有相邻行对放在同一次请求里；另有 1 次连通性检查"

CELLS = [
md("""### 0.6 本章离线示例数据

离线示例按**相邻两行的原文**对应，**只在没有密钥或密钥无效时才会被用到**。
行增减或改写之后，新的行对找不到示例，`ts.call` 会直接说明输入与示例不匹配。"""),

code("""def join_example(probability):
    \"\"\"一个 Noul 问题的离线答案。\"\"\"
    return fake_noul(probability)"""),

md("""---

# 1. 结构恢复

一份丢失了格式的纯文本，句子中间被硬换行切开。模型只回答一个狭窄的问题：**这一对相邻的两行，换行是否把同一个句子切开了？**
拼接和分段全部由代码完成，输出的每一个字符都来自输入。

本笔记只做“拼接”这一遍。官方 cookbook 的第二遍是对拼接出来的每个块做分类（标题、段落、列表等），
需要另外一次请求，这里没有实现，见文末的知识补充。

## 1.1 定义被错误换行的文本

前四行本来是三句话，被切成了四行；最后一行是独立的一段。"""),

code("""LINES = [
    "TypeSafe 返回结构化答案，",
    "代码可以直接消费这些答案，",
    "每个问题都应当足够窄，",
    "让模型在一秒内完成判断。",
    "这是一个新的段落。",
]
print("待恢复文本已定义：行数=", len(LINES), "，相邻行对=", len(LINES) - 1)"""),

code("""# 示例按“相邻两行的原文”对应，不按位置对应：行增减或改写之后，对不上的行对没有示例
OFFLINE = {
    ("TypeSafe 返回结构化答案，", "代码可以直接消费这些答案，"): join_example(.91),
    ("代码可以直接消费这些答案，", "每个问题都应当足够窄，"): join_example(.87),
    ("每个问题都应当足够窄，", "让模型在一秒内完成判断。"): join_example(.78),
    ("让模型在一秒内完成判断。", "这是一个新的段落。"): join_example(.12),
}"""),

md("""## 1.2 所有行对放进同一次请求

每一对相邻的两行对应一个 Noul 问题，问题之间相互独立，所以可以放在同一次请求里。"""),

code('''pairs = [{"id": f"join_{index}", "left": LINES[index], "right": LINES[index + 1]} for index in range(len(LINES) - 1)]
questions = {
    f"join_{index}": Noul(instructions=f"id 为 join_{index} 的这一对相邻两行，换行是否把同一个句子切开了？")
    for index in range(len(pairs))
}
# 只带上示例里有的行对；缺的那几对由 ts.call 报告，不补默认值
offline = {
    f"join_{index}": OFFLINE[(pair["left"], pair["right"])]
    for index, pair in enumerate(pairs)
    if (pair["left"], pair["right"]) in OFFLINE
}

if not pairs:
    print("只有一行（或没有内容）：没有相邻行对，不需要请求。")
    joins = []
else:
    response = ts.call({"pairs": pairs}, questions, offline)
    joins = [response.nouls[f"join_{index}"].noul for index in range(len(pairs))]
    for index, pair in enumerate(pairs):
        print(f"{joins[index]:.2f}  {pair['left']} ⇢ {pair['right']}")'''),

md("""## 1.3 根据概率重建段落"""),

code('''THRESHOLD = 0.50
if len(joins) != max(len(LINES) - 1, 0):
    raise ValueError(f"有 {len(LINES) - 1} 个相邻行对，但上一格只得到 {len(joins)} 个判断：请先重新运行上一格")

paragraphs = [LINES[0]] if LINES else []
for index, probability in enumerate(joins):
    line = LINES[index + 1]
    if probability >= THRESHOLD:
        paragraphs[-1] += line
    else:
        paragraphs.append(line)

print("\\n\\n".join(paragraphs) if paragraphs else "（空文本）")'''),

md("""**观察要点**

- 离线示例里前三对的概率都在 0.78 以上，三行被接回前面的句子；最后一对只有 0.12，最后一行自成一段。
- 行数变成一行时没有相邻行对，代码不发请求；文本为空时输出空结果。
- 模型只判断“这一刀该不该切”，拼回什么文字由代码决定。阈值调高会切出更多段落，调低会合并更多。

以上是离线示例的数值；真实运行时以实际输出为准。"""),

md("""---

# 小结

拼接只依赖相邻两行之间的关系，所以所有判断可以一次请求完成。判断完之后，重建文本不再需要模型。

## 知识补充

- **判断不生成**：让模型判“这里该不该换行”，重建文本由代码拼接，原文一字不丢。
  凡是要保真的处理，都用判断加代码，不要让模型重写。
- **官方的第二遍（本笔记未实现）**：拼接出块之后，再对每个块提一道 `Choice`，在标题、段落、列表项、引用、代码、
  标注之间选择。这些块要等第一遍回答之后才存在，所以是第二次请求。官方在它自己那份备忘录上记录的是
  两次请求、10,211 个输入 token、0.8 秒、0.0015 美元；那是它的文档的数字，不是本笔记的。
  见[官方原文](https://docs.typesafe.ai/cookbooks/autoformat)。
- **直接证据留在代码里**：空行和显式标记（`- `、`1.`、`#`）由代码读取，不交给模型重新判断。"""),
]
