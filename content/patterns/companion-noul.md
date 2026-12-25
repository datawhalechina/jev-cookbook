# 伴随 Noul（Companion Noul）

> 给 Choice（或 Box）配一个询问「是否存在匹配项」的 Noul，让代码知道何时所有选项都不适用。

Choice 问题**永远会挑出一个选项**，哪怕没有任何选项真正适用。把无关输入扔进三个产品选项里，模型仍会选出「最像的那一个」，而且可能给出很高的概率。

解决办法是在**同一请求**中再加一个 Noul 问题：询问「是否有任何一个选项适用？」。只有当这个伴随 Noul 明确为「是」时，代码才采信 Choice 的答案。

```mermaid actions={true} theme={null}
flowchart LR
    msg["用户消息 + 产品列表"]

    subgraph req["Jev 并行评估"]
        product["Choice：哪个产品？"]
        any["Noul：是否在我们的产品中？"]
    end

    msg -- "一次请求" --> req
    req --> check{"Noul > 0.7 ?"}
    check -- "是，且 Choice 概率 > 0.7" --> team["对应产品团队"]
    check -- "0.3 – 0.7 或 Choice 不确定" --> agent["综合客服决定"]
    check -- "< 0.3：忽略 Choice" --> general["通用收件箱"]
```

## 示例：把工单路由到产品团队

假设你只卖三款产品（`desk_pro`、`chair_lite`、`monitor_arm`）。用户发来别的商店的台灯故障或猎头邮件时，单看 Choice 会高置信度误分给 `desk_pro`：

| 消息 | Choice | 最高概率 | 伴随 Noul |
| - | - | - | - |
| 升降桌电机出现异响（140 cm 款） | `desk_pro` | `1.00` | `0.98` |
| 椅子到了但显示器支架没到 | `monitor_arm` | `1.00` | `0.99` |
| 我买的台灯两周后坏了 | `desk_pro` | `0.96` | `0.02` |
| 猎头询问运营负责人是否有空通话 | `desk_pro` | `0.81` | `0.02` |

### 先读 Noul，再信 Choice

```python title="route.py" theme={null}
YES = 0.7
NO = 0.3
PRODUCT_SURE = 0.7

def route(message_id, response):
    about_ours = response.answers["about_our_product"].noul
    product = response.answers["product"]
    product_probability = product.probabilities[product.choice]

    if about_ours < NO:
        # 没有选项适用，忽略 Choice 噪声
        send_to_general_inbox(message_id)
    elif about_ours > YES and product_probability > PRODUCT_SURE:
        # 确实匹配且选中产品把握高
        send_to_product_team(message_id, product.choice)
    else:
        # 边界或不确定，转人工并附建议
        send_to_general_agent(message_id, suggested_product=product.choice)
```

## 为什么通常比 `other` 选项更有效

过去常见做法是在 Choice 里加一个 `other: "其他"`。但 `other` 会和真实产品选项**争夺概率**：一条部分涉及产品、部分涉及其他内容的消息会把概率劈成两半，代码反而不知道怎么办。用伴随 Noul 时，Choice 只专注在真实产品里做相对排序，而 Noul 用清晰的 `true/false` 标准独立回答「是否属于范围内」。官方实测这通常更稳定。

<Note>
  [Box（图像定位）](/primitives/box) 有完全相同的问题：它总会返回一个矩形框。务必搭配一个 Noul（如 <code>"Is there a coffee mug in &#96;photo&#96;?"</code>），让代码判断目标是否真的存在于图中。
</Note>

## 其他变体

* **每个选项各问一个 Noul**：当一条输入可能同时属于多个产品时，直接对每个选项发一个 Noul，全部偏低即表示无匹配。
* **搭配代码抽出的候选集**：先用正则或检索抽出候选值放入 Choice，再配伴随 Noul 判断正确值是否在候选中。

## 相关指南

* [逐行搜索](/cookbooks/semantic_find)：Choice 选最相关行 + Noul 判断文档里是否有答案。
* [函数调用](/cookbooks/function_calling)：可选参数的 Choice 搭配 Noul 判断用户是否提及该参数。
* [技能建议](/cookbooks/skill_suggestion)：Choice 排最佳技能 + 每个候选 Noul 判断是否真的适用。
