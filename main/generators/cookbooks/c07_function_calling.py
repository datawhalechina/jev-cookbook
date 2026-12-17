"""第四章 07《函数调用》：正文由 build_cookbook_notebooks.py 生成到 04_实战指南/。"""
from notebook_support import code, md

TITLE = "函数调用"
DOC = "cookbooks/function_calling"
FILENAME = "07_函数调用"
STRUCTURE = [
    "| 0. 准备 | 安装库、配置客户端、连通性测试、离线示例 | — |",
    "| 1. 函数调用 | Choice 选函数；订单号由代码提取并校验；是否需要确认由代码按函数决定 | 4 条订单请求 · 3 个注册函数 |",
]
CALLS = "4 次实验请求，每条请求一次；另有 1 次连通性检查"

CELLS = [
md("""### 0.6 本章离线示例数据

离线示例按**请求的原文**对应，**只在没有密钥或密钥无效时才会被用到**。
新增一条请求之后找不到示例，`ts.call` 会直接说明输入与示例不匹配。"""),

code('''OFFLINE = {
    "请查询订单 TS-2048 的物流状态，并告诉我预计送达日期。": {
        "function": fake_choice({"lookup_order": .96, "refund_order": .03, "update_address": .01})},
    "订单 TS-2048 买重复了，帮我申请退款。": {
        "function": fake_choice({"lookup_order": .02, "refund_order": .97, "update_address": .01})},
    "把订单 TS-2048 的收货地址改成公司前台。": {
        "function": fake_choice({"lookup_order": .03, "refund_order": .01, "update_address": .96})},
    "订单 TS-2048 和订单 TS-9090 都没到，查一下物流。": {
        "function": fake_choice({"lookup_order": .98, "refund_order": .01, "update_address": .01})},
}'''),

md("""---

# 1. 函数调用

模型只做一件事：从注册清单里选出要调用哪个函数。其余全部在代码里：

- **参数**由代码从输入里提取并校验，模型不生成参数；
- **是否需要用户确认**由代码按函数决定，不问模型；
- **执行**在代码里，模型不接触副作用。

## 1.1 定义请求、函数目录和规则"""),

code('''import re

REQUESTS = [
    "请查询订单 TS-2048 的物流状态，并告诉我预计送达日期。",
    "订单 TS-2048 买重复了，帮我申请退款。",
    "把订单 TS-2048 的收货地址改成公司前台。",
    "订单 TS-2048 和订单 TS-9090 都没到，查一下物流。",
]

FUNCTIONS = {
    "lookup_order": lambda order_id: f"订单 {order_id}：运输中，预计周五送达。",
    "refund_order": lambda order_id: f"订单 {order_id}：退款申请已创建。",
    "update_address": lambda order_id: f"订单 {order_id}：地址修改已提交，等待人工确认。",
}

# 每个函数要不要先得到用户确认，由代码规定。
# 不把它做成同一批请求里的一个问题：同一批里的问题互相独立，
# 回答“要不要确认”时看不到另一个问题选了哪个函数。
REQUIRES_CONFIRMATION = {"lookup_order": False, "refund_order": True, "update_address": True}

QUESTIONS = {
    "function": Choice(
        instructions="用户最想执行哪个函数？",
        criteria={
            "lookup_order": "查询订单物流或状态",
            "refund_order": "申请订单退款",
            "update_address": "修改订单收货地址",
        },
    ),
}

ORDER_ID = re.compile(r"(?<![A-Za-z0-9-])TS-\\d{4}(?![A-Za-z0-9-])")


def extract_order_id(text):
    """返回输入里唯一的订单号；没有，或不止一个，都返回 None。"""
    found = sorted(set(ORDER_ID.findall(text)))
    return found[0] if len(found) == 1 else None


print("函数目录和问题已定义：函数数=", len(FUNCTIONS), "，问题数=", len(QUESTIONS))
for request in REQUESTS:
    print(f"  {extract_order_id(request)!s:10} ← {request}")'''),

md("""## 1.2 调用并让代码完成分派"""),

code('''for request in REQUESTS:
    response = ts.call(request, QUESTIONS, OFFLINE, key=request)
    selected = response.choices["function"].choice
    print(f"请求：{request}")
    print(f"  模型选择：{selected}（confidence={response.choices['function'].confidence:.2f}）")

    if selected not in FUNCTIONS:
        raise ValueError(f"模型返回了未注册的函数：{selected}")
    order_id = extract_order_id(request)
    if order_id is None:
        print("  → 代码没有提取到唯一的订单号：先请用户说明是哪一个订单，不调用任何函数。")
    elif REQUIRES_CONFIRMATION[selected]:
        print(f"  → 代码规定 {selected} 要先确认：暂不执行。")
    else:
        print(f"  → 确定性代码执行：{FUNCTIONS[selected](order_id)}")
    print()'''),

md("""**观察要点**

- 离线示例里四条请求分别走了四条分支：直接执行、退款先确认、改地址先确认、订单号不唯一先澄清。
- 第四条请求里有两个订单号，代码不会替用户挑一个。提取不到订单号时同样不调用函数。
- 执行时传入的订单号是从输入里提取出来的，不是写死的。

以上是离线示例的数值；真实运行时以实际输出为准。"""),

md("""---

# 小结

Choice 只决定“调用哪个已注册函数”。参数、校验、确认要求和副作用都留在 Python 代码里。
把依赖前一个答案的规则写成代码，而不是塞进同一批问题。

## 知识补充

- **选择与执行分离**：模型从注册清单里选，参数解析、权限校验和执行全在代码里。
  模型不可能编造出一个没注册的函数，也不可能直接触发副作用。
- **参数从输入里来**：规则能解析的用正则或解析器，见 [`14_日期抽取.ipynb`](14_日期抽取.ipynb)
  和 [`15_预解析值抽取.ipynb`](15_预解析值抽取.ipynb)；模糊表述才交给语义判断。
- **进阶阅读**：先判断“要不要调工具”再选工具，是 [`../03_架构模式/01_架构模式.ipynb`](../03_架构模式/01_架构模式.ipynb)
  里意图路由的标准前缀。"""),
]
