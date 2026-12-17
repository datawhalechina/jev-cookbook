"""第四章 01《自一致性：Noul》：正文由 build_cookbook_notebooks.py 生成到 04_实战指南/。"""
from notebook_support import code, md

TITLE = "自一致性：Noul"
DOC = "cookbooks/consistency_noul_cookbook"
FILENAME = "01_自一致性Noul"
STRUCTURE = [
    "| 0. 准备 | 安装库、配置客户端、连通性测试、离线示例 | — |",
    "| 1. 自一致性：Noul | 同一量表重复 5 次，统计均值与标准差，把中间概率交给人工 | 车险理赔 · 5 个 Noul 问题 |",
]
CALLS = "5 次实验请求，每次重复各一次；另有 1 次连通性检查"

CELLS = [
md("""### 0.6 本章离线示例数据

下面是 5 次重复的示例答案，**只在没有密钥或密钥无效时才会被用到**。数值按文档风格构造：
有的问题稳定，有的问题在 0.5 附近摆动，用来走通“不确定区间”的分支。

离线示例按**理赔描述的原文**对应：改了 `CLAIM["description"]`，`ts.call` 会直接说明输入与示例不匹配。"""),

code("""_DESCRIPTION = "车辆在雨天打滑撞上护栏，车门凹陷但仍可缓慢行驶。"

_RUNS = [
        {"covered": fake_noul(.84), "repairable": fake_noul(.93), "fraud_flag": fake_noul(.09),
         "rental_eligible": fake_noul(.47), "manual_review": fake_noul(.56)},
        {"covered": fake_noul(.82), "repairable": fake_noul(.92), "fraud_flag": fake_noul(.11),
         "rental_eligible": fake_noul(.51), "manual_review": fake_noul(.59)},
        {"covered": fake_noul(.85), "repairable": fake_noul(.94), "fraud_flag": fake_noul(.08),
         "rental_eligible": fake_noul(.49), "manual_review": fake_noul(.54)},
        {"covered": fake_noul(.83), "repairable": fake_noul(.91), "fraud_flag": fake_noul(.10),
         "rental_eligible": fake_noul(.53), "manual_review": fake_noul(.58)},
        {"covered": fake_noul(.84), "repairable": fake_noul(.92), "fraud_flag": fake_noul(.09),
         "rental_eligible": fake_noul(.50), "manual_review": fake_noul(.57)},
]

# 键是（理赔描述的原文、第几次重复）：改了 CLAIM["description"]，ts.call 就取不到示例
OFFLINE = {(_DESCRIPTION, index): run for index, run in enumerate(_RUNS)}"""),

md("""---

# 1. 自一致性：Noul

对同一份理赔状态重复提问同一个量表，观察每个布尔判断的概率是否稳定；然后把落在中间的概率标成 `uncertain`，
让业务代码把不确定结果交给人工审核，而不是强行变成 True / False。

## 1.1 定义理赔状态

量表里有“是否在承保范围”“是否符合租车条件”这样的问题，所以 state 要带上回答它们所需的事实：保单什么时候生效、
等待期多长、租车条款写了什么。缺了这些事实，模型只能按常识猜。"""),

code("""DESCRIPTION = "车辆在雨天打滑撞上护栏，车门凹陷但仍可缓慢行驶。"
N_RUNS = 5
CLAIM = {
    "claim_type": "车险理赔",
    "description": DESCRIPTION,
    "photos": "已提交车辆侧面和现场照片",
    "policy": "保单在出险前 14 天生效，碰撞险的等待期为 7 天；免责条款只列了酒驾和无证驾驶。",
    "rental_clause": "保单附加条款：车辆维修期间可报销同级别代步车，最长 7 天。",
}
print("state 已定义：车险理赔，字段数=", len(CLAIM))"""),

md("""### 1.2 定义 Noul 量表"""),

code("""QUESTIONS = {
    "covered": Noul(instructions="这份理赔是否属于保单承保范围？"),
    "repairable": Noul(instructions="车辆是否仍然可以维修，而不是必须报废？"),
    "fraud_flag": Noul(instructions="这份理赔是否存在明显的欺诈信号？"),
    "rental_eligible": Noul(instructions="客户是否符合租车替代服务的条件？"),
    "manual_review": Noul(instructions="这份理赔是否应该交给人工审核？"),
}
print("questions 已定义：", len(QUESTIONS), "个 Noul 问题")"""),

md("""### 1.3 重复调用并收集概率

每次重复都是一次独立的请求，五个问题在同一次请求里作答。每次请求的 state 里带一个新的 `uid`：
它只是一串随机字符，不参与判断，作用是让每次重复的 state 都不同（官方 cookbook 的做法）。
服务端对完全相同的请求是否返回完全相同的结果，本笔记没有验证，所以不省掉它。"""),

code("""from secrets import token_hex

runs = []
for index in range(N_RUNS):
    state = dict(CLAIM, uid=f"{index}:{token_hex(4)}")   # 每次重复换一个，只是为了让 state 不同
    # 示例按（理赔描述的原文、第几次）取；改过描述就取不到，由 ts.call 报告
    response = ts.call(state, QUESTIONS, OFFLINE, key=(CLAIM["description"], index))
    sample = {name: answer.noul for name, answer in response.nouls.items()}
    runs.append(sample)
    print(f"第 {index + 1} 次：", " | ".join(f"{k}={v:.2f}" for k, v in sample.items()))"""),

md("""### 1.4 统计稳定性与不确定区间"""),

code("""import statistics


def noul_decision(probability):
    if 0.30 <= probability <= 0.70:
        return "uncertain"
    return "yes" if probability > 0.70 else "no"


for name in QUESTIONS:
    values = [sample[name] for sample in runs]
    if len(values) < 2:
        print(f"{name:18} 重复不足两次：算不出标准差")
        continue
    deviation = statistics.stdev(values)
    mean = statistics.mean(values)
    flips = sum(1 for value in values if noul_decision(value) != noul_decision(mean))
    print(f"{name:18} mean={mean:.2f}  stdev={deviation:.3f}  decision={noul_decision(mean):9}"
          f"  单次结论与均值结论不同的次数={flips}")"""),

md("""**观察要点**

- `noul` 是“为真”的概率本身，没有额外的 confidence 字段。
- 阈值是业务策略，不是模型返回的事实。把 0.30–0.70 留给人工审核，保留的是模型的“不确定”信号；
  离线示例里 `rental_eligible` 和 `manual_review` 就落在这个区间。
- 一组重复的标准差小，只说明这几次请求之间稳定；它不说明结论正确，也不说明换一份理赔还这么稳。

以上是离线示例的数值；真实运行时以实际输出为准。"""),

md("""---

# 小结

重复提问得到的是一组概率，不是一组票。均值和标准差描述这组概率的集中程度；“不确定区间”是代码里的策略，
用来决定哪些结果不自动处理。`uid` 只用来区分重复请求，不参与判断。

## 知识补充

- **重复提问的变化有多小**：官方 cookbook 在 2026-09-11 用 `jev-latest` 把 14 个 Noul 问题各重复了 15 次，
  报告逐问题概率标准差的均值是 0.0102；其中 `covered` 的答案分布在 0.43 到 0.53 之间，跨过了 0.5 这个决策阈值。
  概率很稳，但稳在阈值附近时，动作仍会随微小波动翻转——把中间概率留给人工，处理的就是这种情况。
  来源见[中文镜像的同一篇](https://datawhalechina.github.io/jev-cookbook/cookbooks/consistency_noul_cookbook/)。
- **成本**：Jev 按输入 token 计费、输出免费。重复 n 次请求，输入 token 大约乘 n。把同一个问题在一次请求里
  并排问多遍能否得到不同的样本，取决于服务端怎样处理相同的问题，本笔记没有验证，不把它当作省请求的办法。
- **进阶阅读**：置信度门控见 [`../02_核心概念/04_置信度.ipynb`](../02_核心概念/04_置信度.ipynb)；
  三路分流的完整版见 [`18_基于置信度的分类.ipynb`](18_基于置信度的分类.ipynb)。"""),
]
