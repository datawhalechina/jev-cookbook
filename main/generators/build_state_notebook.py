"""生成 State 章：格式控制实验、上下文增量实验，以及图像与长上下文的开关。"""
from notebook_support import Chapter, notebook_link, sources


def build(variant="online"):
    c = Chapter("state", "TypeSafe 状态实验（State Lab）", "concepts/state",
                "使用字符串、对象和数组表达相同事实，再单独研究订单与政策上下文的作用。",
                "| 1 | 同事实、不同格式 |\n| 2 | 添加订单与政策 |\n| 3 | 字段白名单与避免标签泄漏 |\n| 4 | 图像与长上下文的请求开关 |",
                calls=5, variant=variant)
    c.prepare()
    c.offline_code('''FORMAT_SAMPLE = {"refund_requested": fake_noul(0.96)}   # 三种格式故意给同一个值：离线运行不能用来比较格式
CONTEXT_SAMPLES = [
    {"support": fake_choice({"supported": 0.1, "unsupported": 0.1, "insufficient": 0.8})},
    {"support": fake_choice({"supported": 0.93, "unsupported": 0.03, "insufficient": 0.04})},
]''')
    c.md("""## 📖 理论根基：state 是提供给判断者的材料

state 放内容、事实和相关记录；questions 放评判任务。需要比较的事实放在同一状态里，
例如客户消息、交易记录和退款政策。对象中的具名字段有助于表达各部分关系；简单消息也可以直接用字符串。

state 的数组表达一组材料，不代表多条输入的批量 API。同一请求仍是一个 state，所有问题共享它。

输入形态：字符串、JSON 对象、文本数组，以及 PNG/JPEG 图像（图像放在 `state`、问题的 `instructions` 或 `criteria` 里都可以）。
图像和 Box 定位问题默认关闭，每个带图像的请求都要加 `TypeSafe-Danger-Zone-Images: true` 请求头，Box 要求 Jev 1.14 及以后（含 Jev 1.16），
官方把这两项标为预览功能；音频、视频不支持。默认上下文是每个请求 64k token、单个问题连 state 32k，
加 `TypeSafe-Danger-Zone-Long-Context: true` 请求头后两项都是 262k（Jev 1.13、1.14 和 1.16 均支持）。第 4 节演示开关的写法。
中文输入的效果需要在本任务上验证。

""" + "\n\n" + sources("concepts/state") + " · " + sources("models") + " · " + sources("images"))
    c.md("""## 1. 控制实验 A：只改变表达格式

原理：固定订单号与消息，分别用字符串、对象、数组表达。不能在对象版额外加入政策，再把结果改善归因于“对象更好”。
三种表达的内容一致，但序列化后的文本仍有差异；一次小样本比较不能推断普遍优劣。
""")
    c.mode_step("### 第一步：固定事实",
                '''MESSAGE = "订单 A-104 被扣了两次款，请退还重复扣取的那一笔。"
STATE_VARIANTS = {
    "字符串": "订单号：A-104。客户消息：" + MESSAGE,
    "对象": {"order_id": "A-104", "message": MESSAGE},
    "数组": ["订单号：A-104", "客户消息：" + MESSAGE],
}''',
                '''MESSAGE = "订单 A-104 被扣了两次款，请退还重复扣取的那一笔。"
STATE_VARIANTS = {
    "字符串": "订单号：A-104。客户消息：" + MESSAGE,
    "对象": {"order_id": "A-104", "message": MESSAGE},
    "数组": ["订单号：A-104", "客户消息：" + MESSAGE],
}
# 离线示例按状态的原文对应（state_key 把对象和数组序列化成键）
FORMAT_OFFLINE = {state_key(state): FORMAT_SAMPLE for state in STATE_VARIANTS.values()}''')
    c.step("### 第二步：固定问题\n\n这里不用只在对象中存在的路径，保证问题文本也一致。", '''FORMAT_QUESTIONS = {
    "refund_requested": Noul(instructions="材料中的客户是否明确要求退还款项？"),
}''', "固定模型、题目与事实，记录格式变化。概率不同并不自动代表某个结果更准确。")
    c.mode_step("### 第三步：逐一调用",
                '''format_responses = {
    name: ts.call(state, FORMAT_QUESTIONS, "格式对照：" + name)
    for name, state in STATE_VARIANTS.items()
}''',
                '''format_responses = {
    name: ts.call(state, FORMAT_QUESTIONS, sample_for(FORMAT_OFFLINE, state_key(state)), "格式对照：" + name)
    for name, state in STATE_VARIANTS.items()
}''')
    c.step("### 第四步：显示实际观测", '''for name, response in format_responses.items():
    print({"格式": name, "退款请求概率": response.nouls["refund_requested"].noul})''',
           "离线预览中人为设成相同数值，不能据此声称模型对格式不敏感。真实实验应原样记录全部返回。")
    c.md("""## 2. 控制实验 B：固定对象格式，再补充事实

### 📖 理论根基

原文展示了包含对话、订单和政策的完整状态。这里沿用重复扣款场景，比较材料不足与材料完整两种情况。
把‘信息不足’作为显式选项，避免让模型必须在支持／不支持之间猜测。
""")
    c.step("先定义不包含政策和支付证据的对象。", '''MINIMAL_STATE = {"ticket": {"message": MESSAGE}, "order_id": "A-104"}''')
    c.step("再补充原文场景中的支持对话、订单和政策。", '''ENRICHED_STATE = {
    "ticket": {
        "message": MESSAGE,
        "support_reply": "我们正在核查扣款记录。",
    },
    "order": {
        "id": "A-104",
        "charges": [
            {"amount_usd": 49, "status": "captured"},
            {"amount_usd": 49, "status": "captured"},
        ],
    },
    "refund_policy": "同一订单的重复扣款可以退还重复部分。",
}''', "新增的是可供判断的证据，不是‘正确答案为 supported’这种评测标签。")
    c.step("两种状态使用同一个问题。", '''CONTEXT_QUESTIONS = {
    "support": Choice(
        instructions="仅按提供的扣款证据和退款政策，能否支持客户的退款请求？不要补造缺失事实。",
        criteria={
            "supported": "必要证据与政策已提供，并支持退款",
            "unsupported": "必要证据与政策已提供，但不支持退款",
            "insufficient": "缺少必要证据或政策，无法完成判断",
        },
    ),
}''')
    c.mode_step("执行上下文对照。",
                '''CONTEXT_CASES = [
    ("材料不足", MINIMAL_STATE),
    ("材料完整", ENRICHED_STATE),
]
context_responses = [
    ts.call(state, CONTEXT_QUESTIONS, "上下文：" + name)
    for name, state in CONTEXT_CASES
]''',
                '''CONTEXT_CASES = [
    ("材料不足", MINIMAL_STATE),
    ("材料完整", ENRICHED_STATE),
]
CONTEXT_OFFLINE = {state_key(state): sample for (_, state), sample in zip(CONTEXT_CASES, CONTEXT_SAMPLES)}
context_responses = [
    ts.call(state, CONTEXT_QUESTIONS, sample_for(CONTEXT_OFFLINE, state_key(state)), "上下文：" + name)
    for name, state in CONTEXT_CASES
]''', "这是两个状态各发一次请求。不能把两者的差异直接称为结构化格式带来的提升。")
    c.step("查看选项和不确定性。", '''for (name, _), response in zip(CONTEXT_CASES, context_responses):
    print(name)
    show(response)''',
           "预期前者更可能选 insufficient，但这只是实验假设。如果真实返回不符合预期，应检查问题边界并记录失败。")
    c.md("""## 3. 字段白名单：模型该看什么

原理：数据库记录常含人工标签、内部备注和无关信息。显式挑选输入字段，让实验的数据边界可检查。
下面是本教程的工程扩展：它补充输入构造方法，不新增模型调用。
""")
    c.step("构造一条含评测答案的教学记录。", '''RAW_RECORD = {
    "message": MESSAGE, "order_id": "A-104",
    "expected_label": "supported", "split": "holdout",
    "internal_note": "用于人工验收的记录，不发送模型",
}''')
    c.step("白名单函数只返回所需事实。", '''def make_state(record):
    return {"message": record["message"], "order_id": record["order_id"]}


filtered_state = make_state(RAW_RECORD)''')
    c.step("检查真正将发送的字段。", '''print(json.dumps(filtered_state, ensure_ascii=False, indent=2))
assert "expected_label" not in filtered_state
assert "split" not in filtered_state''',
           "这是确定性输入检查，适合断言。真实预测是否符合人工标签则应进入评估统计。")
    c.md("""## 4. 图像与长上下文的请求开关

图像、Box 问题和长上下文都默认关闭，按请求打开：请求里带图像或 Box 问题时加 `TypeSafe-Danger-Zone-Images: true`；
需要超过默认上下文（每个请求 64k、单个问题连 state 32k）时加 `TypeSafe-Danger-Zone-Long-Context: true`。
两个开关都是普通请求头，Python SDK 通过 `extra_headers` 传入。本节只演示写法，不发请求。

| 开关 | 请求头 | 作用 | 限制 |
|---|---|---|---|
| 图像 | `TypeSafe-Danger-Zone-Images: true` | 允许请求里出现 PNG/JPEG 图像，或提出 Box 问题 | Box 需要 Jev 1.14 及以后（含 Jev 1.16）；缺开关时返回 400 |
| 长上下文 | `TypeSafe-Danger-Zone-Long-Context: true` | 两项上下文上限都提到 262k token | Jev 1.13、1.14 和 1.16 均支持；越长越慢，准确率也可能下降 |

> **2026-12-17 实测案例 C（为什么 36k 输入仍会报错？）**：在长上下文中部放入“唯一的订单编号 K708 的送达城市是福州”，两端各重复 18,000 次 ` blue`，仅问一道城市选择题。开启 `TypeSafe-Danger-Zone-Long-Context: true` 后，`jev-1.14.0` 与 `jev-1.16.0` 均计 **36,373 输入 token** 并答对福州；`jev-1.16.0` 关闭开关时返回 **HTTP 400（`max_tokens_exceeded`）**——虽然总量低于整请求 64k 上限，但**单题连同 state** 已超过默认的 32k 上限。该样本仅验证开关与单条检索，不代表 262k 上限或长文普遍准确率。
""")
    c.code('''IMAGE_HEADERS = {"TypeSafe-Danger-Zone-Images": "true"}
LONG_CONTEXT_HEADERS = {"TypeSafe-Danger-Zone-Long-Context": "true"}


def request_headers(images=False, long_context=False):
    headers = {}
    if images:
        headers.update(IMAGE_HEADERS)
    if long_context:
        headers.update(LONG_CONTEXT_HEADERS)
    return headers


print("纯文本、默认上下文：", request_headers())
print("带图像：            ", request_headers(images=True))
print("长文本：            ", request_headers(long_context=True))
# 真正发送时的写法（这里不执行）：
#   client.system_one(state, questions, extra_headers=request_headers(images=True))''',
           tags=["code-only"])
    c.md("**观察与理解：** 开关只改变服务端接受的输入范围，不改变三种原语的答案形状。是否打开、用哪个模型版本，都要写进实验记录；别人复现时少了请求头会得到 400，而不是相近的结果。图像实验见 " + notebook_link("images", "图像输入") + " 与 " + notebook_link("box", "Box 定位") + "。")
    c.finish("| 对照 | 保持不变 | 改变什么 |\n|---|---|---|\n| A | 事实、问题、模型 | 格式 |\n| B | 对象格式、问题、模型 | 可用事实 |",
             "为至少五条不同消息设计格式对照表；对每条消息保持事实一致。你还需要哪些记录才能让别人复现？",
             "保存完整 state、instructions、criteria、请求模型、实际模型、SDK 版本、请求头开关和运行日期。多样本报告差异；不要只挑最支持结论的一条。",
             f"下一章：{notebook_link('primitives', '原语')}。")
    return c.save()


if __name__ == "__main__":
    print(build())
