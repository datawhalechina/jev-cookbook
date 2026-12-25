# 折叠重复项（Collapse duplicates）

> 对每对条目问一个 Noul：「后者是否是前者的副本？」，在交给下一步处理前先去掉重复内容。

搜索结果、信息流和抓取页面里常混着大量重复副本：同一篇文章换了带 `utm_source` 的网址、被其他媒体加了署名转载、或换了新标题重新发布。如果后续步骤按条计数或加权，就会把同一个来源重复计算。

代码能抓到完全相同的文本或去掉追踪参数后一致的 URL；对于转载改写或换标题的语义副本，只需在**一次请求**中对每一对条目各问一个 Noul，再由代码按排序顺序保留未重复的首条。

```mermaid actions={true} theme={null}
flowchart LR
    results["按排名排列的搜索结果<br/>r1, r2, r3, r4"]

    subgraph req["Jev 并行评估每对组合"]
        p2["Noul：r2 是 r1 的副本吗？"]
        p3["Noul：r3 是 r1 / r2 的副本吗？"]
        p4["Noul：r4 是 r1 / r2 / r3 的副本吗？"]
    end

    results -- "一次请求" --> req
    req --> walk{"按排名顺序遍历（你的代码）"}
    walk -- "与已保留项均 < 0.7" --> keep["保留"]
    walk -- "与任一已保留项 ≥ 0.7" --> drop["丢弃"]
```

## 示例：合并新闻搜索结果

假设道路封闭搜索返回 4 条结果：

* `r1`：原始报道
* `r2`：其他报纸加署名转载（`r2_copies_r1 = 0.96`）
* `r3`：第三家媒体的独立采访报道（`r3_copies_r1 = 0.08`，`r3_copies_r2 = 0.05`）
* `r4`：带追踪参数的同一原页（`r4_copies_r1 = 0.98`，`r4_copies_r2 = 0.47`，`r4_copies_r3 = 0.02`）

按排序遍历并丢弃任何与已保留条目相似概率 ≥ `0.7` 的结果，最终保留 `["r1", "r3"]`。注意 `r4_copies_r2` 虽一并问出但代码从未读取（因为 `r2` 已被丢弃）——这就是[投机式扇出](/patterns/fan-out)的典型用法。

```python title="collapse.py" theme={null}
from typesafe_sdk import Noul, NoulCriteria

DUPLICATE = 0.7

def copy_question(new_id, earlier_id):
    return Noul(
        instructions=f"`results.{new_id}` is a copy of `results.{earlier_id}`",
        criteria=NoulCriteria(
            true="The same page or article: the same text at another address, a mirror, "
                 "a republished copy, or a page that repeats the other almost word for word",
            false="Different pages, even if they agree on the facts or cover the same event",
        ),
    )

def collapse(results):
    ids = list(results)
    questions = {
        f"{new}_copies_{earlier}": copy_question(new, earlier)
        for i, new in enumerate(ids)
        for earlier in ids[:i]
    }
    answers = client.system_one(state={"results": results}, questions=questions).answers

    kept = []
    for new in ids:
        if not any(answers[f"{new}_copies_{earlier}"].noul >= DUPLICATE for earlier in kept):
            kept.append(new)
    return kept
```

## 工程注意

* **先用代码去重**：先去除 URL 追踪参数和做文本哈希精确去重，只把剩余条目送给 Jev。
* **区分「副本」与「观点一致」**：上例的 `false` 标准刻意保留了报道同一事实的独立文章；若想按事件聚类，应换一个问题表述。
* **组合数增长很快**：10 条产生 45 对，20 条产生 190 对，全部计数都会占用[上下文长度](/models#上下文长度)。大量条目建议先用标题相似度或向量召回候选对，再让 Jev 只判断疑似对；或分批到达时逐批与已保留集合比对。
