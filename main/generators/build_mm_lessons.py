"""生成视觉实验室 M1、M2、M5 三册 Notebook 和原创 PNG。"""
from __future__ import annotations

import inspect
import textwrap
from pathlib import Path

import nbformat as nbf
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1] / "MM_多模态决策实验室"
ASSETS = ROOT / "assets"


def md(source):
    return nbf.v4.new_markdown_cell(inspect.cleandoc(source))


def code(source):
    return nbf.v4.new_code_cell(textwrap.dedent(source).strip())


def write_notebook(name, cells):
    notebook = nbf.v4.new_notebook(
        cells=cells, metadata={"kernelspec": {
            "name": "python3", "display_name": "Python 3", "language": "python",
        }},
    )
    for index, cell in enumerate(notebook.cells):
        cell.id = f"lesson-{index:02d}"
    nbf.validate(notebook)
    with open(ROOT / name, "w", encoding="utf-8", newline="\n") as handle:
        nbf.write(notebook, handle)


def card(title):
    image = Image.new("RGB", (640, 300), "#f3f6fa")
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 640, 48), fill="#172b42")
    draw.text((20, 12), title, fill="white", font=ImageFont.load_default(size=19))
    return image, draw


def label(draw, xy, text, size=21, fill="#172b42"):
    draw.text(xy, text, fill=fill, font=ImageFont.load_default(size=size))


def save_image(image, name):
    image.save(ASSETS / name)


def make_media():
    ASSETS.mkdir(exist_ok=True)
    image, draw = card("V1 / STATION PLATFORM")
    for x, y, s in [(80, 115, 24), (220, 128, 19), (374, 161, 9)]:
        draw.ellipse((x, y, x+s, y+s), fill="#172b42")
        draw.rounded_rectangle((x, y+s+3, x+s, y+s*3), radius=3, fill="#245994")
    draw.rectangle((380, 178, 412, 260), fill="#b1c1d1")
    save_image(image, "station.png")

    image, draw = card("V2 / VISIBLE FEATURES")
    draw.ellipse((265, 78, 375, 204), outline="#172b42", width=3)
    for x in (288, 338):
        draw.arc((x, 111, x+15, 124), 0, 180, fill="#172b42", width=3)
    draw.line((305, 166, 336, 166), fill="#172b42", width=3)
    save_image(image, "eye-cues.png")

    image, draw = card("V5 / DESIGN A AND B")
    poster = Image.new("RGB", (214, 196), "#ecba65")
    paint = ImageDraw.Draw(poster)
    paint.rectangle((12, 20, 202, 176), fill="#fdedcf")
    paint.ellipse((23, 34, 145, 156), fill="#266d77")
    paint.polygon(((129, 153), (174, 52), (191, 153)), fill="#dd703d")
    label(draw, (40, 56), "A")
    label(draw, (365, 56), "B")
    image.paste(poster, (40, 85))
    image.paste(poster.filter(ImageFilter.GaussianBlur(5)), (365, 85))
    save_image(image, "poster-pair.png")

    image, draw = card("V4 / DELIVERY TICKET")
    for y, text in enumerate(("REF      ST-014", "LOT      Q08B", "STATUS   READY", "BAY      04")):
        label(draw, (88, 76 + y*47), text, 28)
    save_image(image, "ticket.png")

    image, draw = card("V3 / WORKSTATION CHECK ST-014")
    draw.rounded_rectangle((60, 90, 214, 185), radius=12, fill="#dee7ef", outline="#294865", width=3)
    draw.rectangle((83, 104, 187, 161), fill="#527797")
    draw.polygon(((82, 164), (188, 164), (204, 175), (65, 175)), fill="#294865")
    draw.ellipse((286, 89, 329, 132), fill="#ffbf47", outline="#294865", width=3)
    draw.line((307, 131, 307, 170), fill="#294865", width=4)
    draw.rounded_rectangle((455, 114, 579, 135), radius=5, outline="#294865", width=2)
    draw.rounded_rectangle((455, 114, 541, 135), radius=5, fill="#527797")
    label(draw, (455, 145), "70%")
    label(draw, (60, 220), "Captured at 10:00:08")
    save_image(image, "workstation.png")

    image, draw = card("V3 / PACKING CHECK")
    for y, (want, seen) in enumerate(((2, 2), (3, 2), (1, 1))):
        top = 65 + y*72
        label(draw, (38, top + 10), f"Expected {want}")
        for i in range(seen):
            left = 250 + i*90
            draw.rectangle((left, top, left+60, top+40), fill=("#468586", "#bc7b39", "#51759a")[y])
    save_image(image, "packing.png")


def intro(title, goal):
    return md(f"""
    # {title}

    {goal}

    **运行方式**：在本目录打开 Notebook，使用 Python 3.10+ 的 Jupyter 内核，自上而下运行。
    本地读取课程素材，API 请求 0 次，服务费用 USD 0。正文中的历史分数来自 2026-12-17 归档；
    原创练习在本地运行，工位图另有原生接口联调快照。[课程与数据口径](README.md) · [素材许可](素材来源与许可.md)

    📖 **理论根基**：给模型证据和有限判据，由业务代码处理拒判、权限与下一步。
    [System One 中文参考](https://datawhalechina.github.io/jev-cookbook/concepts/system-one/) ·
    [TypeSafe 原文](https://docs.typesafe.ai/concepts/system-one)
    """)


SHOW_IMAGE = code("""
    import sys
    from pathlib import Path
    from IPython.display import Image, display

    def find_lab_dir():
        for base in (Path.cwd(), *Path.cwd().parents):
            for candidate in (
                base,
                base / "MM_多模态决策实验室",
                base / "main" / "MM_多模态决策实验室",
            ):
                if (candidate / "assets" / "workstation.png").is_file():
                    return candidate
        raise FileNotFoundError("未找到 MM_多模态决策实验室/，请在仓库目录内运行本 Notebook")

    LAB_DIR = find_lab_dir()
    if str(LAB_DIR) not in sys.path:
        sys.path.insert(0, str(LAB_DIR))

    def show(name):
        display(Image(filename=str(LAB_DIR / "assets" / name)))
""")


def m1():
    return [
        intro("M1 · 一张图片提供了哪些证据？", "练习 V1 目标与空间、V2 可见线索、V5 画质与审美。"),
        SHOW_IMAGE,
        md("""## V1 先找人，再数人数

        问“画面有没有人”和“数到几人”。先标出每个可见人形的位置，再写下人数。
        原创站台图中有一个小人被挡住一部分。历史 count-11 的参考是 2 人，GPT-6 Luna 选 2，
        Jev 1.16 与 Gemini Decision 2 选 1。小人物子组按分割面积比筛选，车辆和人物有无题无需输出坐标。
        """),
        code('show("station.png")'),
        code("""
            student_count = None  # 先把 None 改成你数到的人数
            if student_count is not None:
                print("命中" if student_count == 3 else "复查柱子左侧的远处小人")
        """),
        md("""参考答案为 3。业务字段需要人数时，先给计数定义和遮挡口径，再用现场抽检核验。
        只有目标是否出现这一项证据时，记录可见性即可。"""),
        md("""## V2 看到闭眼，能说人困了吗？

        先写出一个可见特征，再判断能否核实困倦。历史 cue-00 的可见线索判为有，
        Jev 与 Gemini 命中，GPT 选无。姿态、动作、闭眼或大幅张口是不同题型；
        画面情绪有 17 道，含插画和动物，标签描述图像表达。"""),
        code('show("eye-cues.png")'),
        code("""
            student = None  # 填入 (看见的线索, 能否确定困倦)，例如 ("闭眼", False)
            if student is not None:
                cue, sleepy = student
                ok = any(k in str(cue) for k in ("闭眼", "合眼", "闭着眼", "闭上眼")) and sleepy is False
                print("命中" if ok else "复查可见条件与推论边界")
        """),
        md("""参考：闭眼可以目视标注，困倦需要其他证据。

        ## V5 清晰度、风格和喜欢程度各问一次

        判断哪张轮廓更清楚、两张属于什么风格，再记录你偏好哪张及理由。
        两张原创海报使用同一构图。历史画质与风格各 20 道可计分；
        另有 20 道偏好题无金标。历史偏好档位 1–4 均分为 2.35 / 2.85 / 2.70
        （Jev / OpenAI / Google），不用于比较正确率。"""),
        code('show("poster-pair.png")'),
        code("""
            answer = None  # 填入 (更清晰的一张, 两张风格是否相同)
            if answer is not None:
                print("命中" if answer == ("A", True) else "复查边缘与配色")
        """),
        md("""参考：A 更清楚，两张都是几何海报。任选一张并写理由即可完成偏好题。
        要评估群体偏好时，让多位读者在隐去模型名的条件下评分，保留各档分布。"""),
    ]


def m2():
    return [
        intro("M2 · 文字与单据", "练习 V4 候选文字识别与图文对齐，为后续屏幕定位打好读字基础。"),
        SHOW_IMAGE,
        md("""## V4 从图中找出批次，再交叉核对行列

        练习图是 PNG 模拟票据。给定候选 Q08B、QO8B、Q088，找出 LOT 的值，
        并找到与同一工单对应的状态。读不清时先记“需复核”，再请求清晰图或机器可读字段。"""),
        code('show("ticket.png")'),
        code("""
            answer = None  # 填入 (LOT, STATUS)
            if answer is not None:
                print("命中" if answer == ("Q08B", "READY") else "复查 LOT 和 STATUS 两行")
        """),
        md("""参考答案为 Q08B 和 READY。删掉候选后再做一次，记录漏字或错行。
        候选里包含正确值会降低任务难度。缩小或遮住批次号后，
        就算模型仍自信也应该要求清晰原图。

        | 历史分组 | 输入与判据 | Jev / OpenAI / Google |
        |---|---|---|
        | ocr | 10 张 MMBench_EN 文字图与 10 张模拟票据，选择匹配文本 | 20 / 20 / 20 |
        | multi | 20 张程序生成的状态表，中文 6、英文 6、日文 4、韩文 4，统一用英文提问 | 20 / 20 / 20 |
        | structuralized_imagetext_understanding | 20 张 MMBench_EN 图文题，按给定候选匹配结构 | 20 / 20 / 20 |

        归档没有覆盖自由 OCR、四语提问或原生 PDF。视觉决策前先检查字是否可辨，
        图中字段粘连或手写模糊时请求补证。[V6 候选点击与 Box](M2b_ComputerUse.ipynb)"""),
    ]


def m5():
    return [
        intro("M5 · 工单材料够验收吗？", "练习 V3 可见条件、装箱与进度，把图像和文本证据交给确定性业务规则。"),
        SHOW_IMAGE,
        md("""## V3 看见亮灯，能证明持续亮了八秒吗？

        工单 ST-014 请求验收打开的笔记本、亮灯和连续亮灯 8 秒。
        先读相同工单的末态图，列出能看到的条件，再列出缺的证据。
        历史 V3 的现场条件、模拟装箱、模拟进度条各 20 题。packing-04 归档中三行均相符，
        Jev 和 Gemini 选相符，GPT 选不符。历史进度条为模拟面板，未覆盖工业验收。"""),
        code('show("workstation.png")'),
        md("""2026-12-23 联调中，GPT-6 Luna 与 Gemini Decision 2 都把图中进度条判为“至少一半且未满”。
        2026-12-25 补跑中，`Jev 1.16.0` 同样判为“至少一半且未满”（conf 1.00，亮灯 0.78，笔记本打开 0.84），
        原生 Box 定位进度条中心命中且 IoU 为 0.759（台灯 0.694、笔记本 0.892，[测量记录](data/jev_live_smoke_20261225.json)）。
        这项单帧读数仅回答进度条和静态可见条件，下面继续验证工单所需的连续时长。
        [三家实时状态与历史数据](README.md#工位图与中文工单的实时联调)"""),
        md("""参考：截图支持此时亮灯，有没有连续亮过八秒需连续观测记录。
        再看一张新增装箱练习。三行中的数量须全部相符，哪一行触发退回？"""),
        code('show("packing.png")'),
        md("""参考：第二行要求 3 件，只显示 2 件。缺照片时请求补证；照片清晰且少件时才判未达标。"""),
        md("""## 同一工单，四种结果

        以下日志为合成输入。observed_seconds 由可信事件记录计算连续观测时长；
        只有一帧或中间存在间断时不能自行填 8 秒。把相同工单的意图改为只读查询，
        看异常写入是否触发人工复核。"""),
        code("""
            from acceptance import Evidence, evaluate

            scenarios = {
                "完整且相符": Evidence("command", True, True, 8, writes=1),
                "可见条件不符": Evidence("command", True, False, 8),
                "只有末态截图": Evidence("command", True, True, None),
                "查询出现写入": Evidence("query", None, True, 8, writes=1),
                "只读查询无写入": Evidence("query", None, True, 8, writes=0),
                "接口读取失败": Evidence("command", True, None, None, read_ok=False),
            }
        """),
        code("""
            for scenario, evidence in scenarios.items():
                print(scenario, *evaluate(evidence), sep=" | ")
        """),
        code("""
            student = ["pass", "fail", "request", "review", "review"]
            results = [evaluate(evidence)[0] for evidence in scenarios.values()]
            assert student == results[:5], "检查清晰反证、缺证与只读查询的区别"
            assert results[-1] == "review"
            print("五个业务场景与读取失败复核均符合预期。")
        """),
        md("""M3 原音、M4 视频、原生 PDF 与跨媒体时间序列属于后续路线图。
        本课使用图像、文本和本地合成日志。"""),
    ]


if __name__ == "__main__":
    make_media()
    write_notebook("M1_看图.ipynb", m1())
    write_notebook("M2_文字与单据.ipynb", m2())
    write_notebook("M5_综合验收.ipynb", m5())
