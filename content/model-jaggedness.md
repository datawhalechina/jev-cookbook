# 模型已知短板（Model jaggedness）

> Jev 并非完美。以下是官方整理并持续更新的已知失败模式与替代做法。

Jev 速度极快、校准良好、擅长常识性判断，但并不适合所有任务。它在 [System One](/concepts/system-one) 直觉判断任务上表现最佳，但在需要多层间接引用、精确数值计算或文本生成时仍可能失手。各版本的行为变化详见[模型变更日志](/changelog)，早期 `jev-1.13` 归档请参见 [Jev 1.13 短板（归档）](/model-jaggedness/jev-1.13)。

## 九类失败模式速查

| # | 失败模式 | 替代做法 |
| - | - | - |
| 1 | [字面解读](#字面解读) | 写出确切条件，并为每个选项编写清晰 `criteria` |
| 2 | [数学与数字](#数学与数字) | 把所有算术与计数留在代码中 |
| 3 | [日期与时间比较](#日期与时间比较) | 先提取组成部分；在代码中比较与计算 |
| 4 | [间接引用](#间接引用) | 减少跳转层级；按路径指明相关状态 |
| 5 | [充满无关细节的大体量状态](#充满无关细节的大体量状态) | 先过滤；只发送问题所需内容 |
| 6 | [对抗性内容](#对抗性内容) | 明确标准，并在上线前充分测试边界与注入样本 |
| 7 | [相互矛盾的 instructions 与 criteria](#相互矛盾的-instructions-与-criteria) | 让 `criteria` 与 `instructions` 含义保持一致 |
| 8 | [Choice 选项顺序](#choice-选项顺序) | 调换选项顺序，复核答案是否保持一致 |
| 9 | [文本生成](#文本生成) | 改用生成式模型 |

## 字面解读

Jev 回答的是你写下的字面问题，而不是你心里想问的意图。限定词、否定词和隐含条件都会按字面解析。

**替代做法：** 在 `instructions` 中写出确切条件，把边界情况放进 `criteria`。若你发现自己在解释「我其实想问的是……」，那就说明缺失了那一半描述；必要时拆成两个字面问题再在代码中组合。

## 数学与数字

Jev 不是计算器，算术逻辑应放在代码里。

### 计数

Jev 无法可靠计数（如单词字符数、词频、长列表条目数）。规模越大误差越大。

**替代做法：** 在代码中遍历候选并对每项提问一个 Noul，再在代码中加总：

```python theme={null}
from typesafe_sdk import Noul, TypeSafeClient

client = TypeSafeClient(model="jev-latest")
YES = 0.5
items = ["typesafe", "apple", "california", "banana", "orange"]

result = client.system_one(
    {"items": items},
    {f"item_{i}": Noul(instructions=f"Is `items[{i}]` the name of a fruit?") for i in range(len(items))},
)
count = sum(result.nouls[f"item_{i}"].noul > YES for i in range(len(items)))
```

### 数值表示

相比十六进制色值、RGB 三元组、汇编或二进制，Jev 更擅长语义名称（如颜色英文名、高级语言）。

**替代做法：** 在代码中完成换算并传入计算结果或命名分桶，只把语义判断留给模型。

### 不要用 Score 做精确插值计算

不要试图用 Score 期望值在两个等级之间反推精确数值；Score 更适合阈值分桶而不是数值回归。

## 日期与时间比较

Jev 把日期当文本而非有序量读取；混合格式、相对时间与财务窗口比较仍可能不可靠。

**替代做法：** 拆分职责：用 Choice（带「未提及」选项）提取年、月、日等封闭集合组成部分，再由代码组装为日期对象做比较、差值与星期运算。详见[日期抽取实战指南](/cookbooks/date_extraction_cookbook)。

## 间接引用

双重否定、属性的属性或多跳推理都会损失准确率。

**替代做法：** 尽量直白表述，并用反引号路径显式指向 `state` 中的相关字段。

## 充满无关细节的大体量状态

无关细节会形成干扰（context rot），降低准确率并增加排障难度。

**替代做法：** 先在代码中检索过滤，仅传必要字段；无法静态过滤时可先用 Noul 筛查相关性（参见[对 RAG 段落分类](/cookbooks/classifying_rag_passages)）。同时注意模型的[上下文长度限制](/models#上下文长度)。

## 对抗性内容

`state` 默认是数据而非敌意指令；注入指令或刻意诱导的文本可能干扰判断（Jev 1.16 已加强指令层级训练，但仍需测试）。

**替代做法：** 在 `criteria` 中写清边界，并在部署前对对抗样本进行充分测试。

## 相互矛盾的 instructions 与 criteria

若 `instructions` 与 `criteria` 语义相反（例如 Noul 的 `true` 指向「否」），表现会明显下降。

**替代做法：** 把 `criteria` 当作 `instructions` 的自然延伸，保持表述清晰一致。

## Choice 选项顺序

官方观察到，在部分情况下 [Choice](/primitives/choice) 选项的排列顺序会影响答案，模型可能偏向靠前的选项。

**替代做法：** 调换选项顺序交叉验证，检查答案是否保持一致。

## 文本生成

Jev 没有经过文本生成训练；强行串联 Choice 拼文字既慢又差。

**替代做法：** 答案空间有界时转为 Choice（或先用正则/LLM 抽候选再交 Jev 挑选）。确实需要自由生成时，请使用生成式 LLM。

<Info>
  **快速自检：** 避免让模型做代码能精确计算的事；避免一题塞入多个判断；避免多层间接推理；避免往 `state` 塞入无关上下文。
</Info>
