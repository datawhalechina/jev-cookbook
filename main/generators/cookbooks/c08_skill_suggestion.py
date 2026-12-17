"""第四章 08《技能推荐》：正文由 build_cookbook_notebooks.py 生成到 04_实战指南/。"""
from notebook_support import code, md

TITLE = "技能推荐"
DOC = "cookbooks/skill_suggestion"
FILENAME = "08_技能推荐"
STRUCTURE = [
    "| 0. 准备 | 安装库、配置客户端、连通性测试、离线示例 | — |",
    "| 1. 技能推荐 | 先判断每个技能与请求是否相关，再从候选里选最先执行的一个 | 会议纪要请求 · 4 个技能 |",
]
CALLS = "4 次相关性判断 + 1 次选择，共 5 次实验请求；另有 1 次连通性检查"

CELLS = [
md("""### 0.6 本章离线示例数据

离线示例按**技能名**对应，**只在没有密钥或密钥无效时才会被用到**。
名册里增加或改名一个技能，就找不到它的示例，`ts.call` 会直接说明输入与示例不匹配。

第二阶段的示例按**候选名单**整体对应：相关性排序之后的前三名变了，示例就对不上。"""),

code('''OFFLINE_RELEVANCE = {
    "meeting_summary": {"relevant": fake_noul(.94)},
    "calendar": {"relevant": fake_noul(.88)},
    "mail": {"relevant": fake_noul(.86)},
    "task": {"relevant": fake_noul(.79)},
}

# 关键词是“相关性前三名”组成的名单；分布覆盖名单里的全部技能，confidence 按 Choice 公式从分布算出
OFFLINE_FIRST = {
    ("meeting_summary", "calendar", "mail"): {
        "best_skill": fake_choice({"mail": .55, "meeting_summary": .30, "calendar": .15})},
}'''),

md("""---

# 1. 技能推荐

分两步：先对名册里的每个技能问一次“这个技能是否可能帮上忙”，按相关性排出候选；再从候选里问一次“应该先执行哪一个”。

这是两个不同的问题。**相关**说的是用不用得上，**先执行**说的是动作的先后，所以第二步的答案可以和相关性排序不同。"""),

md("""## 1.1 定义请求和技能名册"""),

code("""REQUEST = "先给参会人发一封确认邮件，然后把本周会议纪要整理成行动项，并安排下周跟进会议。"
SKILLS = {
    "calendar": "创建和修改日历日程，查询忙闲和会议室",
    "meeting_summary": "整理会议纪要，提取决定、行动项和负责人",
    "task": "创建待办任务，分配成员并跟踪状态",
    "mail": "搜索、起草、回复和发送邮件",
}
SHORTLIST_SIZE = 3
print("技能名册已定义：技能数=", len(SKILLS))"""),

md("""## 1.2 宽召回：每个技能一个 Noul"""),

code('''ranked = []
for name, description in SKILLS.items():
    response = ts.call(
        {"request": REQUEST, "skill": description},
        {"relevant": Noul(instructions="这个技能是否可能帮助完成用户请求？")},
        OFFLINE_RELEVANCE,
        key=name,
    )
    probability = response.nouls["relevant"].noul
    ranked.append((probability, name))
    print(f"{probability:.2f}  {name}: {description}")
ranked.sort(reverse=True)
SHORTLIST = [name for _, name in ranked[:SHORTLIST_SIZE]]
print("按相关性排序的前几名：", SHORTLIST)'''),

md("""## 1.3 在候选中选择最先执行的技能"""),

code('''if not SHORTLIST:
    print("名册是空的：没有可推荐的技能。")
    first = None
else:
    shortlist = {name: SKILLS[name] for name in SHORTLIST}
    question = {"best_skill": Choice(instructions="哪个候选技能应该最先执行？", criteria=shortlist)}
    # 没有这份名单的示例时传空字典：ts.call 会报告缺少的答案，而不是借用别的名单的答案
    offline = OFFLINE_FIRST.get(tuple(SHORTLIST), {})
    answer = ts.call({"request": REQUEST, "shortlist": shortlist}, question, offline).choices["best_skill"]
    first = answer.choice
    print(f"最先执行：{first}（confidence={answer.confidence:.2f}）  概率分布：{answer.probabilities}")
    if answer.confidence < 0.60:
        print("→ 置信度不足，交给用户选择先做哪一项。")
    else:
        print("→ 第一步加载技能：", SKILLS[first])

if first is not None and first != SHORTLIST[0]:
    print(f"注意：相关性最高的是 {SHORTLIST[0]}，最先执行的却是 {first}。"
          "两步问的不是同一件事：前者问用不用得上，后者问先做哪一个。")'''),

md("""**观察要点**

- 离线示例里，相关性排序是 `meeting_summary`、`calendar`、`mail`；第二步选出的却是 `mail`。
  这条请求写的是“先发邮件，然后整理纪要，并安排会议”，按动作的先后，第一个是该先发的那封邮件。
- 第二步的 `confidence` 不高（三个选项、最高概率 0.55，按公式约为 0.33），所以仍然交给用户决定。
  排序可以和相关性不同，但不等于可以不打招呼就自动执行。
- 真实运行时两步各自给出什么答案，以实际输出为准。固定让第二步选第一名或选第几名，都不算验证了推荐。"""),

md("""---

# 小结

两步回答两个问题：每个技能与请求的相关不相关，以及候选里哪一个先执行。候选名单让第二步的选项数固定且很小，
执行顺序仍由代码结合置信度决定。

## 知识补充

- **两段式是扇出的缩影**：第一步对每个候选各问一次是否相关（宽召回），第二步只在少数候选里选（精选）。
- **为什么先 Noul 后 Choice**：Choice 的选项越多，每个选项分到的描述越难区分。先用 Noul 把候选缩到两三个，
  第二步的选项就少了。选项少了是否更准，要在自己的数据上验证。
- **相关性与执行先后分开问**：一条请求里常有几个都用得上的技能，先做哪一个取决于动作的顺序，不是相关性。
- **进阶阅读**：完整的扇出与置信度门控见 [`../03_架构模式/01_架构模式.ipynb`](../03_架构模式/01_架构模式.ipynb)。"""),
]
