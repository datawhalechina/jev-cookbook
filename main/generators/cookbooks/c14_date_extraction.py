"""第四章 14《日期抽取（Date Extraction）》：正文由 build_cookbook_notebooks.py 生成到 04_实战指南/。"""
from notebook_support import code, md

TITLE = "日期抽取（Date Extraction）"
DOC = "cookbooks/date_extraction_cookbook"
FILENAME = "14_日期抽取"
STRUCTURE = [
    "| 0. 准备 | 安装库、配置客户端、连通性测试、离线示例 | — |",
    "| 1. 日期抽取 | 7 道 Choice 只读文本里的日期形态；拼日期、推相对日、闰日和跨年都在代码里 | 6 份中文文档 |",
]
CALLS = "6 次实验请求，每份文档一次；另有 1 次连通性检查"

CELLS = [
md("""---

# 1. 日期抽取（Date Extraction）

目标函数：`extract_date(document, role)`——给定文档与角色短语（如“交回表格的截止日期”），
返回带置信度的日期；拼不出日期，或者置信度不足时，标记送人工。

TypeSafe **只读文本说了什么**（是绝对日期还是相对日期、几月几日、星期几），**从不做日历计算**。
拼年、推“明天 / 下周四”、判断 2 月 29 日存不存在，全在你的代码里完成。

官方原文与中文镜像：
[date_extraction_cookbook](https://docs.typesafe.ai/cookbooks/date_extraction_cookbook) ·
[中文版](https://datawhalechina.github.io/jev-cookbook/cookbooks/date_extraction_cookbook/)。"""),

md("""### 理论根基

| 概念 | 要点 |
|---|---|
| 七个 `Choice` | `mode` + 绝对日期的三项 + 相对日期的三项，一次请求发出 |
| 置信度门控 | 日期的置信度 = 所用各部分里的**最小值**；低于 `REVIEW_BELOW` → 人工 |
| `none` / `out_of_range` | 逃生口：没写，或者写了但不在年份窗口里 → 不猜，交给人 |
| 没写年份 | 先按今年算；已经过去超过 31 天，才理解为明年 |
| 固定 `TODAY` | 相对日期可复现；本笔记与官方一样固定为 2026-07-30（星期四） |"""),

md("""### 1.1 常量与月份 / 星期映射"""),

code('''from datetime import date, timedelta

TODAY = date(2026, 7, 30)       # 固定“今天”，保证相对日期可复现
REVIEW_BELOW = 0.60             # 置信度低于它 → 送人工审核

MONTHS = {
    "January": 1, "February": 2, "March": 3, "April": 4,
    "May": 5, "June": 6, "July": 7, "August": 8,
    "September": 9, "October": 10, "November": 11, "December": 12,
}
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
# 官方的年份窗口是 1900–2050；这里收窄，保持单元格可读
YEAR_WINDOW = list(range(2020, 2031))

print("TODAY =", TODAY, TODAY.strftime("(%A)"))
print("REVIEW_BELOW =", REVIEW_BELOW)'''),

md("""### 1.2 定义日期 Choice 问题工厂

七道题的选项都是固定的名字。模型只做选择，不生成日期字符串。"""),

code('''ABSENT = "文档未陈述该项，或不是此类日期。"


def date_questions(role: str) -> dict:
    """七个 Choice：读日期形态与各部分，不做算术。"""
    return {
        "mode": Choice(
            instructions=(
                f"{role} 是怎么写的？"
                " absolute = 点名月份的日历日期（如 2027年8月14日）；"
                " relative = 相对今天（明天、下周四等）；"
                " none = 文档完全未陈述该日期。"
            ),
            criteria={"absolute": None, "relative": None, "none": None},
        ),
        "month": Choice(
            instructions=f"若 {role} 是绝对日历日期，它在几月？",
            criteria={m: None for m in MONTHS} | {"none": ABSENT},
        ),
        "day": Choice(
            instructions=f"若 {role} 是绝对日历日期，是几号（1–31）？",
            criteria={str(d): None for d in range(1, 32)} | {"none": ABSENT},
        ),
        "year": Choice(
            instructions=(
                f"若 {role} 是绝对日历日期，是哪一年？"
                " 选 none 表示未写年份（由代码推断）；"
                " 选 out_of_range 表示写了但不在列表内。"
            ),
            criteria={str(y): None for y in YEAR_WINDOW}
            | {"out_of_range": "写了年份但不在所列范围内。", "none": "未陈述年份。"},
        ),
        "day_anchor": Choice(
            instructions=f"若 {role} 相对今天，它是哪一天？ today / tomorrow / day_after / weekday。",
            criteria={"today": None, "tomorrow": None, "day_after": None, "weekday": None, "none": ABSENT},
        ),
        "weekday": Choice(
            instructions=f"若 {role} 点名了星期几，是哪一天？",
            criteria={w: None for w in WEEKDAYS} | {"none": ABSENT},
        ),
        "week_offset": Choice(
            instructions=(
                f"若 {role} 点名了星期几，指哪一周？"
                " next = 下周四 / 下周的周四；current = 本周四；none = 仅写周四、无修饰。"
            ),
            criteria={"current": None, "next": None, "none": ABSENT},
        ),
    }


print("问题数:", len(date_questions("截止日期")))
print("mode 选项:", list(date_questions("截止日期")["mode"].criteria))'''),

md("""### 1.3 代码侧：解析星期与拼装日期

`in_year()` 是这一步的护栏：这一年的这一天不存在（比如非闰年的 2 月 29 日）时返回 `None`，
而不是抛异常。没写年份的日期要试今年和明年两年，两次都经过它。"""),

code('''def in_year(year: int, month: int, day: int):
    """这一年的这一天存在就返回它，不存在返回 None。"""
    try:
        return date(year, month, day)
    except ValueError:
        return None


def resolve_weekday(today: date, weekday: str, week_offset: str) -> date:
    """裸星期 = 今天或之后最近的一次；next = 下一日历周；current = 本周。"""
    w = WEEKDAYS.index(weekday)
    this_monday = today - timedelta(days=today.weekday())
    if week_offset == "next":
        return this_monday + timedelta(days=7 + w)
    if week_offset == "current":
        return this_monday + timedelta(days=w)
    return today + timedelta(days=(w - today.weekday()) % 7)


def assemble(parts: dict, today: date = TODAY) -> dict:
    """把模型读到的各部分拼成具体日期。置信度取所用部分里的最小值；
    拼不出日期，或者置信度低于 REVIEW_BELOW，就送人工。"""
    confs = [parts["mode"]["confidence"]]

    def result(resolved, note=""):
        confidence = min(confs)
        return {"date": resolved, "confidence": confidence,
                "needs_review": resolved is None or confidence < REVIEW_BELOW, "note": note}

    mode = parts["mode"]["choice"]
    if mode == "none":
        return result(None, "no such date stated")

    if mode == "absolute":
        month, day, year = (parts[name]["choice"] for name in ("month", "day", "year"))
        confs += [parts[name]["confidence"] for name in ("month", "day", "year")]
        if month not in MONTHS or day == "none":
            return result(None, "absolute date incomplete")
        if year == "out_of_range":
            return result(None, f"year outside {YEAR_WINDOW[0]}-{YEAR_WINDOW[-1]}")
        if year != "none":
            resolved = in_year(int(year), MONTHS[month], int(day))
            return result(resolved, "" if resolved else f"impossible date: {year}-{month}-{day}")
        # 没写年份：先按今年；已经过去超过 31 天，才理解为明年。两年都放不下这一天，就是不可能的日期
        this_year = in_year(today.year, MONTHS[month], int(day))
        if this_year is not None and this_year >= today - timedelta(days=31):
            return result(this_year, "")
        next_year = in_year(today.year + 1, MONTHS[month], int(day))
        if next_year is not None:
            return result(next_year, "")
        return result(None, f"impossible date: {month} {day} in {today.year} and {today.year + 1}")

    if mode == "relative":
        anchor = parts["day_anchor"]["choice"]
        confs.append(parts["day_anchor"]["confidence"])
        offsets = {"today": 0, "tomorrow": 1, "day_after": 2}
        if anchor in offsets:
            return result(today + timedelta(days=offsets[anchor]), "")
        if anchor == "weekday":
            weekday = parts["weekday"]["choice"]
            offset = parts["week_offset"]["choice"]
            confs += [parts["weekday"]["confidence"], parts["week_offset"]["confidence"]]
            if weekday not in WEEKDAYS:
                return result(None, "relative weekday not read")
            return result(resolve_weekday(today, weekday, offset), "")
        return result(None, "relative day not read")

    return result(None, f"unrecognized mode: {mode}")'''),

md("""### 1.4 中文文档数据

六份文档：写了年份的绝对日期、没写年份的日期、没写年份的 2 月 29 日、明天、下周四、以及完全没有日期。"""),

code('''DOC_ABS = "本合同的交回截止日期为 2027年8月14日，逾期视为自动放弃。"
DOC_NO_YEAR = "请于 3 月 15 日前提交年度备案材料。"
DOC_LEAP = "年度审计会议定在 2 月 29 日上午。"
DOC_TOMORROW = "请于明天中午前把签字页扫描件发到经办邮箱。"
DOC_NEXT_THU = "设计评审安排在下周四下午两点，会议室 B。"
DOC_MISSING = "请尽快交回签字页。如有问题联系行政前台。"

# (文档, 角色, 代码应当拼出的日期)
EXAMPLES = [
    (DOC_ABS, "交回表格的截止日期", date(2027, 8, 14)),
    (DOC_NO_YEAR, "备案材料提交日", date(2027, 3, 15)),
    (DOC_LEAP, "年度审计会议日期", None),
    (DOC_TOMORROW, "签字页提交日", date(2026, 7, 31)),
    (DOC_NEXT_THU, "设计评审日期", date(2026, 8, 6)),
    (DOC_MISSING, "交回表格的截止日期", None),
]

for document, role, expected in EXAMPLES:
    print(f"role={role!r}  expected={expected or 'none'}")
    print(f"   doc: {document}")'''),

md("""### 1.5 本章离线示例数据

离线示例按**文档原文**对应，**只在没有密钥或密钥无效时才会被用到**。
七道题的选项直接取自问题工厂；选项很多，所以每道题的分布用准备段的 `spread()` 构造，覆盖全部选项，
`confidence` 再按公式从分布算出。
改了文档、角色或选项之后找不到对应的示例，`ts.call` 会直接说明输入与示例不匹配。"""),

code('''OPTIONS = {part: list(question.criteria) for part, question in date_questions("日期").items()}


def example(**picks) -> dict:
    """一份文档的离线答案。picks 形如 month=("August", .96)；没写到的部分一律选 none。"""
    answer = {}
    for part, options in OPTIONS.items():
        option, probability = picks.get(part, ("none", .90))
        answer[part] = fake_choice(spread(options, option, probability))
    return answer


OFFLINE = {
    DOC_ABS: example(mode=("absolute", .97), month=("August", .96), day=("14", .98), year=("2027", .95)),
    DOC_NO_YEAR: example(mode=("absolute", .95), month=("March", .91), day=("15", .93)),
    DOC_LEAP: example(mode=("absolute", .94), month=("February", .90), day=("29", .95)),
    DOC_TOMORROW: example(mode=("relative", .94), day_anchor=("tomorrow", .96)),
    DOC_NEXT_THU: example(mode=("relative", .93), day_anchor=("weekday", .95),
                          weekday=("Thursday", .97), week_offset=("next", .94)),
    DOC_MISSING: example(mode=("none", .46)),
}'''),

md("""### 1.6 调用 TypeSafe 并拼装结果"""),

code('''def read_parts(document: str, role: str) -> dict:
    """一次请求 → {部分: {choice, confidence}}。示例按文档原文取。"""
    questions = date_questions(role)
    resp = ts.call(document, questions, OFFLINE, key=document)
    return {part: {"choice": resp.choices[part].choice, "confidence": resp.choices[part].confidence}
            for part in questions}


def extract_date(document: str, role: str) -> dict:
    return assemble(read_parts(document, role))


rows = []
for document, role, expected in EXAMPLES:
    r = extract_date(document, role)
    rows.append((role, r))
    mark = "OK" if r["date"] == expected else "XX"
    got = r["date"].isoformat() if r["date"] else "none"
    print(f"{mark}  {role:<12} got={got:<10} conf={r['confidence']:.2f}"
          f"  {'review' if r['needs_review'] else 'accept'}  {r['note']}")'''),

md("""### 1.7 只测代码：换一个“今天”，再算没写年份的 2 月 29 日

`assemble()` 不请求模型。手写一份模型答案，换三个不同的“今天”调用它：
今年和明年都不是闰年；今年是闰年但那天已经过去；明年是闰年。"""),

code('''def parts_with(**choices) -> dict:
    """手写一份模型答案（每部分置信度都是 0.95），只用来测代码。"""
    return {part: {"choice": choices.get(part, "none"), "confidence": .95} for part in date_questions("日期")}


leap = parts_with(mode="absolute", month="February", day="29")
for today in (date(2026, 7, 30), date(2024, 7, 1), date(2027, 12, 1)):
    r = assemble(leap, today=today)
    got = r["date"].isoformat() if r["date"] else "none"
    print(f"今天 {today}，文档写“2 月 29 日”（没写年份）→ {got}  {r['note']}  "
          f"{'review' if r['needs_review'] else 'accept'}")

r = assemble(parts_with(mode="absolute", month="August", day="14", year="out_of_range"))
print("年份写了但不在窗口里 →", r["note"])'''),

md("""### 1.8 按置信度分流：自动接受 vs 人工审核"""),

code('''confident = [(role, r) for role, r in rows if not r["needs_review"]]
review = [(role, r) for role, r in rows if r["needs_review"]]

print(f"自动接受 ({len(confident)}):")
for role, r in confident:
    print(f"  - {role} → {r['date']}  (conf {r['confidence']:.2f})")

print(f"\\n送人工 ({len(review)}):")
for role, r in review:
    print(f"  - {role}  (conf {r['confidence']:.2f} / {r['note']})")'''),

md("""**观察要点**（离线示例的数值）

- **2027年8月14日**：`mode=absolute`，月份选项 `August`、日期 `14`、年份 `2027`，代码拼出 `2027-08-14`；
- **3 月 15 日（没写年份）**：今天 是 2026-07-30，2026-03-15 已经过去超过 31 天，代码理解为 2027-03-15；
- **2 月 29 日（没写年份）**：2026 年和 2027 年都不是闰年，两天都不存在。结果是“不可能的日期”，送人工，
  没有抛异常。1.7 里换了三个“今天”：前两种同样送人工，今天是 2027-12-01 时拼出 2028-02-29；
- **明天**：相对锚点 `tomorrow`，相对固定的 `TODAY` 得到 2026-07-31；
- **下周四**：`weekday=Thursday` 加 `week_offset=next`，得到 2026-08-06（日历周的约定写在代码里）；
- **没有日期**：`mode=none`，日期为空，不论置信度多高都送人工。
  真实运行时模型读到什么，以实际输出为准。"""),

md("""---

# 小结

| 步骤 | 谁负责 |
|---|---|
| 读 mode / 月日年 / 星期 | TypeSafe `Choice` |
| 拼 `date`、推相对日、处理闰日与跨年 | 你的代码 |
| 是否送审 | 拼不出日期，或所用部分的最低置信度 < `REVIEW_BELOW` |

## 知识补充

- **官方的数字**：官方同样固定 `TODAY = 2026-07-30`，在 4 份文档的 6 个日期上得到 6 个与期望一致的结果，
  置信度在 0.66 到 1.00 之间，5 个自动接受、1 个送人工（`jev-1.14.0`）。官方没有报告准确率、可解析率、token 或费用。
  这些是官方实测数字，不是本笔记的离线演示数值。
- **年份窗口**：官方是 1900–2050，这里收窄到 2020–2030。官方还提到另一种做法：先用代码把文本里像年份的数字挑出来，
  只把这些候选给模型选——那是 [`15_预解析值抽取.ipynb`](15_预解析值抽取.ipynb) 的做法。
- **读的是形态，不是生成**：让模型在固定选项里选，而不是生成日期字符串；拼装和校验都在代码里，格式不会跑偏。
- **相对日期依赖“今天”**：生产中用真实日期，并把它和结果一起记下来，否则结果不可复现。"""),
]
