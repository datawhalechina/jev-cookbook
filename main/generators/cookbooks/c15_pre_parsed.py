"""第四章 15《预解析值抽取（Pre-Parsed Value Extraction）》：正文由 build_cookbook_notebooks.py 生成到 04_实战指南/。"""
from notebook_support import code, md

TITLE = "预解析值抽取（Pre-Parsed Value Extraction）"
DOC = "cookbooks/pre_parsed_value_extraction_cookbook"
FILENAME = "15_预解析值抽取"
STRUCTURE = [
    "| 0. 准备 | 安装库、配置客户端、连通性测试、离线示例 | — |",
    "| 1. 预解析值抽取 | 代码用正则找出候选 → Choice 从候选里挑 → 代码逐字复制并规范化；选了 `none` 或没有候选时明确记为“没找到” | 中文邮件 · 联系方式 · 发票 |",
]
CALLS = "4 次实验请求（每份文档一到两次）；另有 1 次连通性检查"

CELLS = [
md("""---

# 1. 预解析值抽取（Pre-Parsed Value Extraction）

TypeSafe 的 `Choice` **只能从你给出的选项里挑**，所以先在代码里找出候选：

1. **正则 / 解析器**在文本中找出候选（宁多勿漏、去重、保持文档顺序）；
2. **TypeSafe**挑出问题所问的那一个，可以附带读属性（币种、是扣款还是贷记）；
3. **代码**逐字复制选中的片段并规范化。

选项就是正则找到的片段本身，所以模型返回的只能是你已经有的字符串（或者 `none`），
它不可能编造一个值，也不可能把一位数字抄错。官方把这一步概括为：模型负责选，字符串归代码。

官方原文与中文镜像：
[pre_parsed_value_extraction_cookbook](https://docs.typesafe.ai/cookbooks/pre_parsed_value_extraction_cookbook) ·
[中文版](https://datawhalechina.github.io/jev-cookbook/cookbooks/pre_parsed_value_extraction_cookbook/)。"""),

md("""### 理论根基

| 概念 | 要点 |
|---|---|
| 选项 = 候选片段 | `choice` 是某个片段的原样复制，或者逃生口 `none` |
| `none` 逃生口 | 没有候选合适时显式承认。它不是一个值，代码不能拿它去解析；官方页面没有演示这一步，本笔记补上 |
| 代码拥有字符串 | 规范化（转小写、E.164、`Decimal`）全在代码侧 |
| 候选有上限 | 一道 Choice 最多 255 个选项；候选太多时先用代码缩小范围 |
| 可选 `Noul` | 例如金额是扣款还是贷记 |"""),

md("""### 1.1 定义正则与辅助函数

`take()` 是 `none` 的出口：挑选的答案要么变成一个候选片段，要么变成 `None`。
后面的规范化函数都认得 `None`，不会再出现把 `"none"` 当成金额去解析、或者把空字符串拼成 `"+"` 的情况。"""),

code('''import re
from decimal import Decimal

NONE = "none"           # 每个挑选题的逃生口：没有候选合适
CHOICE_LIMIT = 255      # 官方文档：一道 Choice 最多 255 个选项

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"\\(?\\+?\\d[\\d\\s()\\-.]{6,}\\d")
# 带货币符号（$ € £ ¥）或中文“元”的数字。小数部分有多长就取多长，不截断
MONEY_RE = re.compile(r"(?:[$€£¥]\\s?\\d[\\d,]*(?:\\.\\d+)?|\\d[\\d,]*(?:\\.\\d+)?\\s?元)")


def find(pattern, text: str) -> list:
    """代码侧的候选发现：高召回正则，去重，按文档顺序。"""
    seen = set()
    out = []
    for match in pattern.findall(text):
        span = match.strip()
        if span and span not in seen:
            seen.add(span)
            out.append(span)
    return out


def pick_question(candidates: list, question: str) -> Choice:
    """从候选片段里挑一个的 Choice：选项就是候选的原样复制，外加逃生口 none。"""
    if len(candidates) + 1 > CHOICE_LIMIT:
        raise ValueError(f"候选有 {len(candidates)} 个，超过 Choice 的上限 {CHOICE_LIMIT}：请先用代码缩小范围")
    return Choice(instructions=question,
                  criteria={c: None for c in candidates} | {NONE: "这些候选都不符合问题所问的值。"})


def take(answer, candidates: list):
    """把挑选的答案变成可用的片段。选中的候选原样返回；
    没有答案（没有候选，所以没有提问），或者模型选了 none，返回 None。"""
    if answer is None or answer.choice == NONE:
        return None
    if answer.choice not in candidates:
        raise ValueError(f"模型返回了候选之外的值：{answer.choice!r}")
    return answer.choice


def to_decimal(value):
    """把选中的金额片段解析成 Decimal（逗号分组、句点是小数点）。没有选中的片段时返回 None。"""
    if value is None:
        return None
    digits = re.sub(r"[^\\d.]", "", value)
    return Decimal(digits) if digits else None


def to_e164(value):
    """把选中的电话片段规范成 E.164，只认三种写法：带 + 的国际写法、1 开头的 11 位大陆手机号、
    0 开头的座机号（去掉开头的 0）。没有选中的片段，或者不是这三种写法时，返回 None。"""
    if value is None:
        return None
    digits = re.sub(r"\\D", "", value)
    if value.strip().startswith("+"):
        return "+" + digits
    if len(digits) == 11 and digits.startswith("1"):
        return "+86" + digits
    if digits.startswith("0"):
        return "+86" + digits[1:]
    return None


print("辅助函数已定义：find / pick_question / take / to_decimal / to_e164")'''),

md("""### 1.2 三份文档与代码找到的候选"""),

code('''EMAIL_DOC = """From: 王丹 <dana.whit@xinghe.cn>
To: billing@xinghe.cn
Cc: orders@xinghe.cn
Reply-To: dana.personal@gmail.com

各位好——这单请不要发到账单别名。收据请寄到我的个人邮箱。谢谢，王丹。"""

PHONE_DOC = """星河科技上海办联系方式：前台总机 (021) 5555-0199，
传真 (021) 5555-0142，紧急请打我手机 138-0013-8000。"""

MONEY_DOC = """发票 INV-2087
小计：¥1,200.00
税额：¥115.50
应付合计：¥1,315.50
上月已抵扣的善意贷记：¥50.00"""

CURRENCIES = ("USD", "EUR", "GBP", "CNY", "JPY")

emails = find(EMAIL_RE, EMAIL_DOC)
phones = find(PHONE_RE, PHONE_DOC)
amounts = find(MONEY_RE, MONEY_DOC)
print("邮箱候选 :", emails)
print("电话候选 :", phones)
print("金额候选 :", amounts)'''),

md("""### 1.3 本章离线示例数据

离线示例按（**请求名、文档原文**）对应，使用冻结的原始候选集合，**只在没有密钥或密钥无效时才会被用到**。
`ts.call` 取不到对应的一项时，会直接说明输入与示例不匹配（修改文档不会先在构造示例阶段报错）。
每个挑选题的分布用准备段的 `spread()` 构造，覆盖全部候选和 `none`，`confidence` 按公式从分布算出。"""),

code('''_DEFAULT_EMAILS = ["dana.whit@xinghe.cn", "billing@xinghe.cn", "orders@xinghe.cn", "dana.personal@gmail.com"]
_DEFAULT_PHONES = ["(021) 5555-0199", "(021) 5555-0142", "138-0013-8000"]
_DEFAULT_AMOUNTS = ["¥1,200.00", "¥115.50", "¥1,315.50", "¥50.00"]
OFFLINE = {
    ("邮件：收据地址与发件地址", EMAIL_DOC): {
        "receipt": fake_choice(spread(_DEFAULT_EMAILS + [NONE], "dana.personal@gmail.com", .98)),
        "sender": fake_choice(spread(_DEFAULT_EMAILS + [NONE], "dana.whit@xinghe.cn", .99)),
    },
    ("电话：经办人手机", PHONE_DOC): {
        "mobile": fake_choice(spread(_DEFAULT_PHONES + [NONE], "138-0013-8000", .97)),
    },
    ("发票：币种与两个金额", MONEY_DOC): {
        "currency": fake_choice(spread(CURRENCIES, "CNY", .92)),
        "total": fake_choice(spread(_DEFAULT_AMOUNTS + [NONE], "¥1,315.50", .96)),
        "credit": fake_choice(spread(_DEFAULT_AMOUNTS + [NONE], "¥50.00", .95)),
    },
    ("发票：扣款还是贷记", MONEY_DOC): {
        "total_due": fake_noul(.03),
        "goodwill_credit": fake_noul(.96),
    },
}'''),

md("""### 1.4 中文邮件：按角色挑选邮箱

两个问题（收据寄到哪、发件地址是哪）用同一批候选，放在同一次请求里。"""),

code('''if emails:
    answers = ts.call(
        EMAIL_DOC,
        {
            "receipt": pick_question(emails, "发件人希望把收据寄到哪个邮箱地址？"),
            "sender": pick_question(emails, "这封邮件的发件地址是哪个（From 行）？"),
        },
        OFFLINE,
        key=("邮件：收据地址与发件地址", EMAIL_DOC),
    ).choices
else:
    print("正则没有找到任何邮箱：不请求模型，两项都记为“没找到”。")
    answers = {}

# 代码逐字复制选中的片段，再转成小写；选了 none 就是没找到，不做任何解析
for name, label in (("receipt", "收据地址"), ("sender", "发件地址")):
    value = take(answers.get(name), emails)
    answer = answers.get(name)
    confidence = f"（confidence {answer.confidence:.2f}）" if answer is not None else ""
    print(f"{label}: {value.lower() if value else '没找到'} {confidence}")'''),

md("""### 1.5 电话：挑选经办人的手机号"""),

code('''if phones:
    answer = ts.call(
        PHONE_DOC,
        {"mobile": pick_question(phones, "哪个号码是经办人的直接手机 / 移动电话？")},
        OFFLINE,
        key=("电话：经办人手机", PHONE_DOC),
    ).choices["mobile"]
else:
    print("正则没有找到任何电话：不请求模型，记为“没找到”。")
    answer = None

mobile = take(answer, phones)
if mobile is None:
    print("经办人手机: 没找到")
else:
    print(f"经办人手机: {mobile}  （confidence {answer.confidence:.2f}）")
    print("E.164:", to_e164(mobile) or "没有规范化：不是本笔记认得的三种写法")'''),

md("""### 1.6 发票金额：挑总额与贷记，再判断是扣款还是贷记

第一问：币种和两个金额相互独立，放在同一次请求里。"""),

code('''if amounts:
    picked = ts.call(
        MONEY_DOC,
        {
            "currency": Choice(instructions="这些金额使用的是哪种货币？", criteria={code: None for code in CURRENCIES}),
            "total": pick_question(amounts, "哪个金额是客户必须支付的应付合计？"),
            "credit": pick_question(amounts, "哪个金额是已抵扣的善意贷记？"),
        },
        OFFLINE,
        key=("发票：币种与两个金额", MONEY_DOC),
    ).choices
else:
    print("正则没有找到任何金额：不请求模型，三项都记为“没找到”。")
    picked = {}

currency = picked["currency"].choice if "currency" in picked else None
if currency is not None and currency not in CURRENCIES:
    raise ValueError(f"模型返回了选项之外的币种：{currency!r}")
total = take(picked.get("total"), amounts)
credit = take(picked.get("credit"), amounts)
print("币种:", currency, "  应付合计:", total, "  善意贷记:", credit)'''),

md("""第二问：选中的金额是扣款还是贷记。问题里要写明是哪个金额，所以要等第一问的答案出来；
选中的金额有几个，就问几道，放在同一次请求里。没选中任何金额时不发请求。"""),

code('''wanted = [("total_due", "应付合计", total), ("goodwill_credit", "善意贷记", credit)]
questions = {
    name: Noul(instructions=f"金额 {value} 对客户而言是贷记或退款，而不是扣款（charge）吗？")
    for name, label, value in wanted
    if value is not None
}
kinds = ts.call(MONEY_DOC, questions, OFFLINE, key=("发票：扣款还是贷记", MONEY_DOC)).nouls if questions else {}

for name, label, value in wanted:
    if value is None:
        print(f"{label}: 没找到")
        continue
    p_credit = kinds[name].noul
    print(f"{label}: {value} → {to_decimal(value)} {currency}"
          f"（{'credit' if p_credit > 0.5 else 'charge'}，P(credit)={p_credit:.2f}）")'''),

md("""### 1.7 边界（只测代码，不请求模型）

- 小数只有一位、或者不止两位时，正则取完整的数字，不截断；
- 没有选中片段时，金额和电话都是 `None`，不是异常，也不是 `"+"`；
- 模型选了候选之外的值时，代码直接报错，不把它当成结果。"""),

code('''print("小数位数不同：", find(MONEY_RE, "预付款 ¥12.5，尾款 300 元，汇率 0.125 元。"))
print("解析结果：", [to_decimal(value) for value in find(MONEY_RE, "¥12.5 / ¥1,315.50 / 0.125 元")])
print("没有选中片段时：金额", to_decimal(None), "，电话", to_e164(None))
print("座机：", to_e164("(021) 5555-0199"), "；带国际区号：", to_e164("+1 (415) 555-0177"))
print("认不出的写法：", to_e164("555-0199"))

from types import SimpleNamespace
try:
    take(SimpleNamespace(choice="138-0013-8001"), phones)
except ValueError as error:
    print("候选之外的值：", error)'''),

md("""**观察要点**（离线示例的数值）

- **邮件**：正则找出四个地址。正文说“收据请寄到我的个人邮箱”，收据地址是 `dana.personal@gmail.com`（confidence 0.98）；
  发件地址是 `From` 行的 `dana.whit@xinghe.cn`（0.99）。同一批候选，问的角色不同，答案就不同；
- **电话**：号码本身看不出哪一个是手机，周围的“手机”“紧急”才是信号。选中的是 `138-0013-8000`（0.96），
  代码把它规范成 `+8613800138000`；
- **金额**：应付合计 `¥1,315.50` 解析成 `1315.50 CNY`，P(credit)=0.03，是扣款；
  善意贷记 `¥50.00` 解析成 `50.00 CNY`，P(credit)=0.96，是贷记；
- **边界**：`¥12.5` 和 `0.125 元` 都取到完整的数字；没有选中片段时金额和电话是 `None`。
  真实运行时模型选中哪个候选，以实际输出为准。"""),

md("""---

# 小结

| 步骤 | 工具 |
|---|---|
| 找候选 | `re`（高召回、去重、保持文档顺序） |
| 挑角色 | TypeSafe `Choice`（选项 = 候选片段 + `none`） |
| 属性 | `Choice`（币种）或 `Noul`（扣款还是贷记） |
| 规范化 | 代码：转小写 / E.164 / `Decimal`；`none` 与没有候选都记为“没找到” |

## 知识补充

- **官方的数字**（`jev-1.14.0`；页面没有给出日期、准确率、token 或费用）：官方的三份英文文档里，
  收据地址的 confidence 是 0.97、发件地址是 1.00；手机号是 1.00，国家 US 是 1.00，规范化得到 `+14155550177`；
  应付合计 `$1,315.50` 解析成 1315.50 USD，是扣款，P(credit)=0.03；贷记 `$50.00` 是 50.00 USD，是贷记，P(credit)=0.98。
  这些是官方实测数字，不是本笔记的离线演示数值。
- **和官方的三处差别**：官方每个问题单独请求，一共 9 次；这里把同一份文档上相互独立的问题放在同一次请求里，一共 4 次。
  官方页面没有处理模型选 `none` 的情形，这里把它当作“没找到”。
  官方用 `phonenumbers` 库、按模型读出的国家解析电话；这里没有装这个库，只认三种写法，生产环境请用专门的库。
- **小数点的约定**：`to_decimal` 假定逗号分组、句点是小数点。遇到 `€1.315,50` 这样的写法，
  官方的建议是另加一道 `Noul`，问小数点用的是哪个符号，再由代码分支。
- **候选太多时**：先在代码里缩小范围（限定章节、限定长度），再交给模型。
- **同类**：[`14_日期抽取.ipynb`](14_日期抽取.ipynb)、[`11_引用核查.ipynb`](11_引用核查.ipynb) 用的是同一种分工——
  代码能查的先查，模型只在固定选项里判断。"""),
]
