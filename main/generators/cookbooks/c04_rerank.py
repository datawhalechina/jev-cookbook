"""第四章 04《重排序（Re-ranking）》：正文由 build_cookbook_notebooks.py 生成到 04_实战指南/。"""
from notebook_support import code, md

TITLE = "重排序（Re-ranking）"
DOC = "cookbooks/rerank_typesafe"
FILENAME = "04_重排序"
STRUCTURE = [
    "| 0. 准备 | 安装库、配置客户端、连通性测试、离线示例 | — |",
    "| 1. 重排序 | 对每个“查询–候选”对打相关性概率，再分别演示重排与过滤 | 撤销转账查询 · 4 个候选 |",
]
CALLS = "4 次实验请求，每个候选一次；另有 1 次连通性检查"

CELLS = [
md("""### 0.6 本章离线示例数据

离线示例按**（查询原文，候选原文）**对应，**只在没有密钥或密钥无效时才会被用到**。
查询或候选改了（增、删、换文字），就找不到对应的示例，`ts.call` 会直接说明输入与示例不匹配。"""),

code('''_DEFAULT_QUERY = "如何撤销一笔尚未结算的转账？"
OFFLINE = {
    (_DEFAULT_QUERY, "你可以在转账详情页点击撤销；已结算的转账需要联系客服。"): {"relevant": fake_noul(.93)},
    (_DEFAULT_QUERY, "如果转账已经结算，收款方需要主动退回资金。"): {"relevant": fake_noul(.78)},
    (_DEFAULT_QUERY, "退款通常会在五个工作日内原路返回。"): {"relevant": fake_noul(.19)},
    (_DEFAULT_QUERY, "银行卡挂失后，请在安全中心重新设置登录密码。"): {"relevant": fake_noul(.07)},
}'''),

md("""---

# 1. 重排序（Re-ranking）

对每个“查询–候选”对提出一个 Noul 问题，得到“这段候选是否直接回答查询”的概率，再由代码决定怎样使用这些概率：
**重排**调整顺序但不丢候选，**过滤**保留原顺序但丢掉低分候选。两件事用的是同一组概率，目的不同。

## 1.1 定义查询和候选段落

候选按检索器返回的顺序排列，最相关的并没有排在最前——这正是需要重排的情形。"""),

code("""QUERY = "如何撤销一笔尚未结算的转账？"
CANDIDATES = [
    "银行卡挂失后，请在安全中心重新设置登录密码。",
    "退款通常会在五个工作日内原路返回。",
    "如果转账已经结算，收款方需要主动退回资金。",
    "你可以在转账详情页点击撤销；已结算的转账需要联系客服。",
]
print("查询已定义：候选数=", len(CANDIDATES))
for number, passage in enumerate(CANDIDATES, 1):
    print(f"  原始第 {number} 位：{passage}")"""),

md("""## 1.2 为每个候选构造问题并调用

每个候选单独一次请求：state 是“查询 + 这一个候选”，问题只有一个。"""),

code("""scores = []
for number, passage in enumerate(CANDIDATES, 1):
    response = ts.call(
        {"query": QUERY, "candidate": passage},
        {"relevant": Noul(instructions="这段候选内容是否直接回答用户的问题？")},
        OFFLINE,
        key=(QUERY, passage),
    )
    probability = response.nouls["relevant"].noul
    scores.append((probability, passage))
    print(f"原始第 {number} 位: relevance={probability:.2f}  {passage}")"""),

md("""## 1.3 重排与过滤"""),

code("""ranked = sorted(scores, key=lambda item: item[0], reverse=True)
print("重排：全部保留，只调整顺序")
for rank, (probability, passage) in enumerate(ranked, 1):
    print(f"  第 {rank} 名 {probability:.2f}  {passage}")

THRESHOLD = 0.50
kept = [item for item in scores if item[0] >= THRESHOLD]
print(f"\\n过滤：顺序不变，丢掉低于 {THRESHOLD} 的候选，保留 {len(kept)} / {len(scores)} 条")
for probability, passage in kept:
    print(f"  {probability:.2f}  {passage}")"""),

md("""**观察要点**

- 重排只用概率的相对大小，一个候选都不丢；过滤用固定阈值，顺序保持检索器给的顺序。
- 离线示例里，原始第 4 位的候选相关性最高，重排后排到第 1；过滤留下两条，顺序仍是原始顺序。
- 概率只说明“是否直接回答”，不说明“回答得对不对”。两种用法都以它为输入，保不保留、留几条是代码的策略。

以上是离线示例的数值；真实运行时以实际输出为准。"""),

md("""---

# 小结

模型给每个“查询–候选”对一个概率；排序、阈值和保留几条都是代码的事。重排和过滤用的是同一组概率，
改动策略不需要重新请求。

## 知识补充

- **一组可以追溯的数字**（本仓库收录的 SciFact 重排序实验，不是本笔记的实测）：
  在固定抽取的 80 条 SciFact 查询上，Jev 的 nDCG@10 比不精排高 0.0778，比传统精排高 0.0332。
  相较传统精排，P50 从 202.5 ms 增至 2075.2 ms，单次估算费用从 0.00034 美元增至 0.00227 美元，约为 10.2 倍和 6.7 倍。
  该实验未做显著性检验，80 条查询上的差值不能外推成普遍优势。
  耗时按“每个候选一次请求、30 个候选并发”的调用方式统计，里面包含 30 次独立请求的开销；
  费用是估算值，不能用它反推 token 数。
  数字见原文正文和文中的对照表：[收录的实验文章](../11_知识库/jev-cookbook/18-wechat-rerank-experiment/article.md)。
- **排序与过滤是两件事**：同一组实验里，用 0.5 做过滤阈值会误删 18.8% 的金标文档。这是过滤的代价，不是排序的；
  只改变排序不会丢掉任何候选。过滤的写法见 [`10_RAG段落分类.ipynb`](10_RAG段落分类.ipynb)。
- **阈值是应用策略**：0.50 只决定“是否保留”，不改变排名；调阈值不需要重跑模型。"""),
]
