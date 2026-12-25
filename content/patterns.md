# 模式

> 用 TypeSafe 构建系统的架构模式。

TypeSafe 的设计定位是嵌入更大的系统中，用 AI 驱动决策。学会以离散、原子的决策来思考——它们组合成复杂的系统行为——是充分发挥 TypeSafe 效能的一项关键技能。

本节假设你已了解 [TypeSafe 原语](/primitives)并理解[置信度的工作原理](/confidence)。如果还没有，请先阅读这两部分。

## 官方架构模式（7 种）

| 模式 | 它做什么 | 收益 |
| - | - | - |
| [投机式扇出](/patterns/fan-out) | 在单次调用中发送多个问题（含推测性问题），让代码决定哪些结果相关 | 成本、速度 |
| [先用 Noul 筛查](/patterns/noul-screen) | 先问一个低成本是/否问题，只有明确为「是」时才执行昂贵的后续步骤 | 成本、速度 |
| [伴随 Noul](/patterns/companion-noul) | 为 Choice 或 Box 配一个 Noul，判断「是否存在匹配项」，避免无解时强行匹配 | 可靠性 |
| [置信度门控路由](/patterns/confidence-routing) | 对 Score 答案检查置信度，低置信度交给人工，其余按分数路由 | 可靠性、安全性 |
| [概率阈值路由](/patterns/probability-routing) | 为风险更高的动作设置更高的概率阈值，答案决定做什么、概率决定做不做 | 可靠性、安全性 |
| [组合评分](/patterns/composite-scoring) | 将多个维度的分析合并为单一加权评分 | 成本、可靠性、速度 |
| [折叠重复项](/patterns/collapse-duplicates) | 两两询问 Noul「后者是否是前者的副本」，在后续步骤阅读前丢弃重复内容 | 成本、可靠性 |

<Note>
  旧版文档中的[意图路由（旧版归档）](/patterns/intent-routing)已由官方拆分为[概率阈值路由](/patterns/probability-routing)与[置信度门控路由](/patterns/confidence-routing)。为兼容第 3 章 Notebook，本站仍保留旧版页面供对照查阅。
</Note>

## 按目标选择模式

每种模式都把判断拆成小的 System One 问题，并把控制权留在代码中：Jev 返回每个问题的概率，代码决定下一步动作。你可以按目标选择：

* **降低成本。**[投机式扇出](/patterns/fan-out)把所有问题打包进一次请求；[先用 Noul 筛查](/patterns/noul-screen)避免在不需要的输入上运行昂贵的后续阶段。
* **安全执行。**[概率阈值路由](/patterns/probability-routing)为高风险动作设定更高的概率阈值；[置信度门控路由](/patterns/confidence-routing)把分布在量规上的不确定 Score 交给人工；[伴随 Noul](/patterns/companion-noul) 识别所有选项都不匹配的情况。
* **组合判断。**[组合评分](/patterns/composite-scoring)按你可控的权重汇总多个 Score。
* **清洗列表。**[折叠重复项](/patterns/collapse-duplicates)在检索结果、信息流和抓取页面进入下一步之前去除重复项。

<Tip>
  我们始终乐于了解大家如何使用我们的原语。如果你发现了一个值得分享的优秀用例，欢迎告诉我们！
</Tip>
