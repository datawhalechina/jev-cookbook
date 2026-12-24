"""01 · 认识 Jev：模型、上手与场景。

合并原 01 简介 / 02 快速开始 / 03 场景地图 / 09 AI 入门四章为单一介绍章节，
结构与官方文档阅读顺序一致（Introduction → Quickstart → Use Case Map → AI Primer），
并补充 jev-cookbook 知识库的社区实测认知。
"""
from notebook_support import Chapter, notebook_link, sources


def build(variant="online"):
    c = Chapter(
        "introduction",
        "认识 Jev：模型、上手与场景（Introduction Lab）",
        "introduction",
        "先亲手发出第一次请求，再弄清 Jev 是什么、用在哪、概率为什么可信，并附社区实测补充与一个综合实验。",
        "| 1 | 三分钟上手：亲手发出第一次请求 |\n"
        "| 2 | Jev 是什么：与 LLM 的区别、三种原语 |\n"
        "| 3 | 场景地图：什么活儿适合交给 Jev |\n"
        "| 4 | 概率为什么可信：训练目标与校准 |\n"
        "| 5 | 知识补充：社区实测（jev-cookbook）|\n"
        "| 6 | 综合实验：赛事指挥台 |",
        calls=4,
        variant=variant,
    )
    c.prepare()

    # ── 1. 三分钟上手 ─────────────────────────────────────────────
    c.md("""## 1. 三分钟上手：第一次请求

**最快的方式**：打开官方 [Playground](https://console.typesafe.ai/playground)，粘贴任意文本，加一个问题就能看到答案。不想登录也可以直接发 HTTP：

```bash
curl -X POST https://api.typesafe.ai/v1/systemone \\
  -H "Authorization: Bearer $TYPESAFE_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"state": "连续三天连不上 Stripe，每天在丢订单，尽快处理！",
       "model": "jev-latest",
       "questions": {"urgency": {"type": "noul", "instructions": "这条消息是否表达了紧迫性？"}}}'
```

下面用 SDK 做同样的事，并在**一次调用**里同时问三种原语——这是 System One 的核心体验：一发请求，三份带概率的答案。
三种问题类型（`Choice` 选择、`Score` 评分、`Noul` 是非）先照着写，下一节解释每一种。""")
    c.code('''EXP_STATE = ("用户：我连续三天没能把 Stripe 账户连上，集成一直失败，"
             "每耽误一天都在丢订单，请尽快处理！")

EXP_QUESTIONS = {
    "urgency": Noul(instructions="这条消息是否表达了紧迫性？"),
    "intent": Choice(instructions="用户的主要诉求是什么？", criteria={
        "troubleshoot": "希望排查或修复连接问题",
        "refund": "要求退款或赔偿",
        "inquiry": "只是咨询，不要求立即处理"}),
    "frustration": Score(instructions="用户的受挫程度如何？", criteria=[
        "平静，仅陈述事实", "有些不满", "强烈不满，有流失风险"]),
}''')
    c.offline_code('''# 本章的离线示例：键是原始输入字面量（不绑定可变变量 EXP_STATE）。改了输入，sample_for 会报出取不到示例。
OFFLINE = {
    ("用户：我连续三天没能把 Stripe 账户连上，集成一直失败，"
     "每耽误一天都在丢订单，请尽快处理！"): {
        "urgency": fake_noul(0.94),
        "intent": fake_choice({"troubleshoot": 0.82, "refund": 0.03, "inquiry": 0.15}),
        "frustration": fake_score({0: 0.05, 1: 0.35, 2: 0.6},
                                  ["平静，仅陈述事实", "有些不满", "强烈不满，有流失风险"]),
    },
}''')
    c.mode_code(
        '''resp_a = ts.call(EXP_STATE, EXP_QUESTIONS, "实验A·三原语一次调用")
show(resp_a)''',
        '''resp_a = ts.call(EXP_STATE, EXP_QUESTIONS, sample_for(OFFLINE, EXP_STATE), "实验A·三原语一次调用")
show(resp_a)''',
    )
    c.md("**观察与理解：** 三份答案来自**同一次网络往返**；`Choice`/`Score` 带 confidence，`Noul` 的不确定性直接体现在概率靠近 0.5。三个问题相互独立——如果改 `intent` 的措辞会牵动 `urgency` 的数值，说明问题写得不够原子。调用时记得同时记录请求的 `MODEL`（别名或具体版本）与响应回显的 `resp_a.model`：别名会随发布前移，只有响应的 `model` 才标明实际作答版本。真实运行时以实际输出为准，离线示例只说明三种答案的形状。")

    # ── 2. Jev 是什么 ──────────────────────────────────────────────
    c.md("""## 2. Jev 是什么

一句话：**Jev 是 TypeSafe 的旗舰模型，也是第一个「System One」模型——输入是状态（state）加一组类型化的问题（questions），输出是类型化的答案加概率分布。没有文本生成，也没有解析。**

传统 LLM 为人类阅读写文本；当代码需要做判断时，就得把生成的文字再解析回程序可依赖的形式——这一步既慢又脆。Jev 直接跳过这两步：像 LLM 一样读懂自然语言，但只返回**你问的那几个数**。

### 与 LLM 的区别（官方对比）

| 维度 | 聊天大模型 | Jev（System One） |
|---|---|---|
| 训练目标 | 生成讨人喜欢的回复（RLHF） | 校准决策（RLCD）：概率对齐真实结果 |
| 输出 | 一段自由文本 | 类型化取值 + 概率分布（由你的问题定义） |
| 会做什么 | 写作、代码、解释推理 | 只做判断；不写回复、不解释推理 |
| 适合谁消费 | 人 | 程序：分支、排序、路由 |

几个边界（以官方 [Models](https://docs.typesafe.ai/models) 与 [Images](https://docs.typesafe.ai/images) 页为准，2026-12 查看）：

- **输入**：state 可以是字符串、JSON 对象或文本数组，也可以放 PNG/JPEG 图像。图像和 Box 定位问题默认关闭，
  每个带图像的请求都要加 `TypeSafe-Danger-Zone-Images: true` 请求头，Box 要求 Jev 1.14 及以后（含 Jev 1.16）；
  官方把这两项标为预览功能，格式和限制可能随版本变化。音频、视频不支持。图像实验见
  """ + notebook_link("images", "图像输入") + " 与 " + notebook_link("box", "Box 定位") + """。
- **上下文**：默认每个请求 64k token（state 加全部问题）、单个问题连 state 32k。需要更长输入时，
  每个请求加 `TypeSafe-Danger-Zone-Long-Context: true` 请求头，两项上限都提到 262k；Jev 1.13、1.14 和 1.16 均支持，
  请求越长越慢，准确率也可能下降。
- **版本与长期支持**：截至 2026-12-23，官方提供 `jev-1.13.0`、`jev-1.14.0` 与首个 LTSafe 版本 `jev-1.16.0`（2026-12-16 发布，至少支持至 2028-12-16，退役前至少提前 12 个月通知）。长期支持不保证每次推理输出逐位相同，也不保证实验性请求头接口长期不变；调好业务阈值或做评测时请显式传具体版本号，并核对响应的 `model` 字段。
- **名字**借自《思考，快与慢》的「系统 1」——快速直觉判断，不是对人类思考的科学复现。

### 先学三种通用判断，图像定位另用 Box

| 原语 | 问题类型 | 示例输出 |
|---|---|---|
| `Choice` | 从选项中选一个 | `choice: "billing"` + 各选项概率 + `confidence` |
| `Score` | 按有序标准打分 | `score: 1.4`（0=平静, 1=沮丧, 2=非常沮丧）+ 各级概率 + `confidence` |
| `Noul` | 某陈述是否为真 | `noul: 0.95`（“是”的概率本身，没有单独的 confidence） |
| `Box`（图像扩展） | 目标在图像的哪里 | 归一化四边坐标 + `confidence`（需 Jev 1.14+ 与图像开关） |

三种通用问题可以在**一次调用里混用**，每个问题并行、相互独立地对照同一 state 求值——加问题几乎不增加延迟，但输入过长仍可能变慢或降低准确率，因此仍要裁剪出判断所需的最小 `state`。

**提问纪律：每个问题只问一件专家几秒内能下结论的事（原子判断）。** 复杂判断拆成多个独立问题，在代码里用自有逻辑加权组合——优先级变了只改代码系数，不用改提示词。

### 速度与价格量级

输入 $0.042 / 百万 token，**输出免费**（官方 Models 页）。官方用例页以「约 150 ms 的实时速度」描述 Jev；
社区基准 JevBench v1.2.8 在生产 API 上测得的端到端延迟是 p50 0.65 s、p95 0.72 s。两个数字口径不同，
引用时要说明来源；本仓库各 Notebook 的执行记录里记的是每一次调用的端到端耗时。

阅读：""" + sources("introduction"))

    # ── 3. 场景地图 ──────────────────────────────────────────────
    c.md("""## 3. 场景地图：什么活儿适合交给 Jev

官方 Use Case Map 整页回答这一个问题。五大类用法（下表是官方页面的归类和说法，不是本仓库的测速结果）：

| 用法 | 官方的说法 |
|---|---|
| 自动化软件里的语义判断 | 代码管流程，Jev 出判断；可以后台批量运行，不用人盯 |
| 实时应用 | 以实时速度出答案，可以放进游戏和用户界面 |
| 大数据上的批量判断 | 同一个判断跑一百万次，成本远低于大模型调用 |
| 万能校验器 | 查幻觉、查引用是否支撑结论、查越狱与违规话术 |
| 给大模型当管家 | 决定哪条请求发给哪个模型；拦住注入与泄露 |

官方归纳的判断形态，每一种都落到三种原语上：

- **是哪一类？** 意图 / 主题 / 风险类型 → `Choice`
- **有没有？** 垃圾 / 欺诈 / 紧迫 / 敏感信息 → `Noul`
- **打几分？** 严重度 / 相关性 / 质量 → `Score`
- **该走哪条路？** 工具选择 / 人工升级 / 队列分派 → `Choice` + 代码分支
- **找最相关的？** 语义搜索 / RAG 上下文 / 排序 → 检索与排序组合
- **核对有没有错？** 引用支持 / 策略违规 → `Noul` 逐条校验
- **抽特征或字段？** 购买意图喂预测模型 / 从文本回填表单 → `Score` / `Choice`

两个边界（从官方用例读出，非官方明文）：各场景几乎都配「不确定就转人工」——法务、理赔、招聘淘汰这类高风险终审不能全交给它；需要长篇写作或开放推理时转交大模型，Jev 在前面把「该走哪条路」快速定下来。

阅读：""" + sources("concepts/use-case-map"))

    # ── 4. 训练目标与校准 ─────────────────────────────────────────
    c.md("""## 4. 概率为什么可信：训练目标与校准

预训练模型之后有三条改造路线（官方 AI Primer）：**RLHF** 把模型变成聊天机器人；**RLVR** 造出会推理但更慢更贵的模型；**RLCD**（面向校准决策的强化学习）是 Jev 走的第三条路——训练模型返回**决策和校准概率**，而不是文本。

校准的含义：**按一组预测衡量**。给 0.8 概率的事件，长期发生频率应接近 80%；它不保证任何单次预测正确。""")
    c.step("用 20 条人工数据直观感受「校准」——预测 0.2 的那 10 条里实际发生了 2 条（20%），预测 0.8 的那 10 条里发生了 8 条（80%），两组都「准」，但组内单次仍会错：",
           '''groups = {0.2: [1] * 2 + [0] * 8, 0.8: [1] * 8 + [0] * 2}
for p, labels in groups.items():
    print(f"预测概率 {p}：{len(labels)} 条，实际发生 {sum(labels)} 条（{sum(labels) / len(labels):.0%}），"
          f"组内仍有 {labels.count(0)} 次没发生")''',
           "校准好 ≠ 单次必对。工程上正确的用法：用概率做群体决策（路由、排序、抽检），单点高风险动作交给阈值和人工复核。这 20 条是手写的示意数据，不是 Jev 的输出。")

    # ── 5. 社区实测补充 ───────────────────────────────────────────
    c.md("""## 5. 知识补充：社区实测认知（jev-cookbook）

以下数字全部来自 [datawhalechina/jev-cookbook](https://github.com/datawhalechina/jev-cookbook) 知识库收录的实验报告，快照见本仓库 `11_知识库/jev-cookbook/`。它们是别人在特定日期、特定数据上的测量，不是本教程的实测。

**JevBench v1.2.8**（知识库 `15-jevbench/RESULTS-v1.2.md`）：36 个上榜系统里 **Jev 1.13.0 综合分排第 1（75.4）**；
分层准确率为 easy 100%、standard 99.0%、judge 94.5%、hard 74.1%；生产 API 的 p50 延迟 0.65 s、p95 0.72 s；
按每次决策平均 950 个输入 token 估算，每 1,000 次决策约 **$0.0399**。
同一知识库的早期版本（v1.1）把 242 道题隔约 16 分钟跑了两遍，只有 3 个答案变化（1.2%）——端点不是确定性的，
读表时约 1 个百分点的差距应视为噪声。

**Jev 能替代 Rerank 吗**（知识库 `18-wechat-rerank-experiment`）：在固定抽取的 80 条 SciFact 查询上，Jev 的 nDCG@10 比不精排高 0.0778，比传统精排高 0.0332。
相较传统精排，P50 从 202.5 ms 增至 2075.2 ms，单次估算费用从 0.00034 美元增至 0.00227 美元，约为 10.2 倍和 6.7 倍。
该实验未做显著性检验。耗时按“每个候选一次请求、30 个候选并发”统计，费用是估算值，不能反推 token 数。

**fast-jev-compaction**（知识库 `04`，Claude Code 压缩插件的生产用法）：每次工具调用和结果在**一次快请求里逐条打分**，过期内容丢弃、保留的保持原文——用 Jev 的判断替代有损摘要。

**智能家居**（官方 [demos/smart-home](https://docs.typesafe.ai/demos/smart-home) + 本仓库第五章的可运行复刻）：
一次调用捆绑 10 个问题（意图、是否复合、范围、房间、设备类别 + 五类设备动作预判），代码端剪枝无关分支；
复合指令再用 Noul 判「谁必须先于谁」做串并行编排——「投机式多问 + 原子组合」的完整实战。""")

    # ── 6. 综合实验：赛事指挥台 ───────────────────────────────────
    c.md("""## 6. 综合实验：赛事指挥台

一次夜跑赛事收到三条现场消息。我们让 Jev 在**每条消息一次请求**中回答三个独立问题（哪类事件 `Choice`、要多快处理 `Score`、是否需要人工 `Noul`），再由 Python 按规则分流——模型管语义，代码管规则。

分流规则全部写在代码里：

| 条件 | 动作 |
|---|---|
| 医疗类事件 | 一律转人工（确定性规则，不看模型概率） |
| 其他事件，`requires_human` ≥ 0.7 | 转人工 |
| 其他事件，`requires_human` < 0.7 | 交给对应小组自动处理 |
| 响应时限 | `priority` 的期望分四舍五入到最近一档；置信度低于 0.5 表示档位含糊，时限改由人工确认 |""")
    c.code('''INCIDENTS = [
    {"id": "runner_injury", "state": {
        "event": "海湾夜跑 10 公里", "time": "19:12",
        "message": "2.4 公里蓝旗处有跑者脚踝扭伤，无法继续前进，请派人协助。"}},
    {"id": "water_station", "state": {
        "event": "海湾夜跑 10 公里", "time": "19:13",
        "message": "7 号补水站的纸杯用完了，但仓库还有整箱，麻烦补送两箱。"}},
    {"id": "shirt_pickup", "state": {
        "event": "海湾夜跑 10 公里", "time": "19:15",
        "message": "完赛T恤的领取处是先到先得吗？明天早上还能领吗？"}},
]

INCIDENT_QUESTIONS = {
    "incident_type": Choice(instructions="这条赛事消息主要属于哪类事件？", criteria={
        "medical_help": "跑者受伤或需要现场医疗",
        "supplies": "物资补给问题",
        "event_info": "赛事信息咨询"}),
    "priority": Score(instructions="需要多快处理？", criteria=[
        "可赛后处理", "30 分钟内", "10 分钟内", "必须立即"]),
    "requires_human": Noul(instructions="是否需要人工到场介入？"),
}''')
    c.code('''ROUTES = {"medical_help": "医疗组", "supplies": "补给组", "event_info": "赛事 FAQ"}
LEVELS = ["可赛后处理", "30 分钟内", "10 分钟内", "必须立即"]
ALWAYS_HUMAN = {"medical_help"}   # 不可妥协的规则写在代码里，不交给模型概率
HUMAN_THRESHOLD = 0.7             # 其余类别：模型认为需要人工的概率达到它就转人工
PRIORITY_CONFIDENCE = 0.5         # 时限分数比它还含糊时，不替人工决定时限


def dispatch(response):
    kind = response.choices["incident_type"].choice
    human = response.nouls["requires_human"].noul
    priority = response.scores["priority"]
    if kind in ALWAYS_HUMAN:
        need, reason = True, "医疗类事件一律转人工"
    else:
        need = human >= HUMAN_THRESHOLD
        reason = f"需要人工的概率 {human:.2f} {'≥' if need else '<'} {HUMAN_THRESHOLD}"
    if priority.confidence < PRIORITY_CONFIDENCE:
        timing = "档位含糊，时限由人工确认"
    else:
        timing = LEVELS[round(priority.score)]
    return {"route": ROUTES[kind] + ("（转人工）" if need else ""), "reason": reason,
            "timing": timing, "priority_score": round(priority.score, 2)}''')
    c.offline_code('''# 离线示例按状态的原文对应；取不到会报错，不借用别的消息的答案。
OFFLINE.update({state_key(incident["state"]): answers for incident, answers in zip(INCIDENTS, [
    {"incident_type": fake_choice({"medical_help": 0.9, "supplies": 0.06, "event_info": 0.04}),
     "priority": fake_score({0: 0, 1: 0, 2: 0.15, 3: 0.85}, LEVELS),
     "requires_human": fake_noul(0.93)},
    {"incident_type": fake_choice({"supplies": 0.88, "medical_help": 0.06, "event_info": 0.06}),
     "priority": fake_score({0: 0.1, 1: 0.7, 2: 0.2, 3: 0}, LEVELS),
     "requires_human": fake_noul(0.22)},
    {"incident_type": fake_choice({"event_info": 0.9, "supplies": 0.05, "medical_help": 0.05}),
     "priority": fake_score({0: 0.8, 1: 0.2, 2: 0, 3: 0}, LEVELS),
     "requires_human": fake_noul(0.04)},
])})''')
    c.mode_code(
        '''for incident in INCIDENTS:
    state = incident["state"]
    r = ts.call(state, INCIDENT_QUESTIONS, f"指挥台·{incident['id']}")
    print(incident["id"], "→", dispatch(r))''',
        '''for incident in INCIDENTS:
    state = incident["state"]
    r = ts.call(state, INCIDENT_QUESTIONS, sample_for(OFFLINE, state_key(state)), f"指挥台·{incident['id']}")
    print(incident["id"], "→", dispatch(r))''',
    )
    c.md("**观察与理解：** 模型只回答了三组数；「医疗类一律转人工」「≥0.7 转人工」「时限怎么取」这三条规则完全在代码里——改规则不重跑模型、不碰提示词。把不可妥协的规则写进确定性代码，正是官方推荐的分工。下面的格子用固定答案检查规则的每一条分支，不发请求。")
    c.code('''from types import SimpleNamespace


def fixed(kind, score, confidence, human):
    return SimpleNamespace(
        choices={"incident_type": SimpleNamespace(choice=kind)},
        scores={"priority": SimpleNamespace(score=score, confidence=confidence)},
        nouls={"requires_human": SimpleNamespace(noul=human)},
    )


for label, response in [
    ("医疗类，模型说不需要人工", fixed("medical_help", 3.0, 1.0, 0.10)),
    ("补给类，模型说需要人工", fixed("supplies", 1.1, 0.7, 0.75)),
    ("补给类，时限在两端各一半", fixed("supplies", 1.0, 0.0, 0.20)),
]:
    print(f"{label} → {dispatch(response)}")''',
           tags=["fixed-responses"])
    c.md("三个结果分别是：医疗类即使模型给出 0.10 仍然转人工；补给类在 0.75 时转人工；时限分布 {0: 0.5, 2: 0.5} 的期望分是 1.0，但 Score 置信度按官方公式是 0（概率离最可能级别 0 的加权距离是 1.0，和均匀分布一样远），所以标为「档位含糊」，不直接四舍五入成「30 分钟内」。")

    c.finish(
        "| 概念 | 一句话 |\n|---|---|\n| System One | 状态+类型化问题 → 带概率的类型化答案 |\n| 三原语 | Choice 选、Score 评、Noul 判 |\n| 原子问题 | 一题只问一件事，组合交给代码 |\n| 校准 | 群体频率对齐，不保证单次正确 |\n| 规则放哪 | 不可妥协的规则写进代码，概率只用来分流 |",
        "把「该不该给这条工单升级到人工？」设计成一个合格的问题。它该用哪种原语？什么样的写法违反了原子性？再想想：赛事指挥台里如果把「医疗类一律转人工」改成「医疗类且 requires_human ≥ 0.7 才转人工」，会多出什么风险？",
        "「升级到人工」混了两个判断：问题严重不严重（Score 或 Noul）+ 当前自动流程能不能处理（Noul/Choice）。合格写法是拆成两个独立问题，由代码组合；一个 Noul 同时问两件事，任一因素翻转都会污染概率。"
        "把医疗规则交给概率，模型一次低估就会漏掉一次救助，所以这类规则留在代码里。"
        f"下一章：{notebook_link('system_one', 'System One')} 深入单次调用机制；想先练原语可看{notebook_link('primitives', '原语')}。",
    )
    return c.save()


if __name__ == "__main__":
    print(build())
