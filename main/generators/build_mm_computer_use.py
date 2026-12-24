"""生成 Computer Use 定位 Notebook、合成屏幕和两张等比几何示意。"""
from __future__ import annotations

import json

from build_mm_lessons import ASSETS, ROOT, SHOW_IMAGE, card, code, intro, label, md, save_image, write_notebook

UI = {
    "desktop": ("DESKTOP", (80, 195, 255, 240), (167, 217), True),
    "web": ("WEB", (425, 115, 545, 157), (490, 135), True),
    "mobile": ("MOBILE", (253, 75, 369, 112), (310, 94), True),
    "missing": ("DESKTOP / MISSING CONTROL", (80, 195, 255, 240), None, False),
    "disabled": ("MOBILE / DISABLED CONTROL", (253, 75, 369, 112), (310, 94), False),
}


def make_ui():
    ASSETS.mkdir(exist_ok=True)
    for name, (title, target, point, enabled) in UI.items():
        image, draw = card(title)
        if name in {"desktop", "missing"}:
            draw.rectangle((38, 65, 601, 260), fill="#d5e3ec")
            draw.rounded_rectangle((355, 115, 496, 160), 5, fill="#e7edf5", outline="#587287")
            label(draw, (368, 127), "Files")
        elif name == "web":
            draw.rectangle((30, 65, 610, 265), fill="#dde8f2", outline="#607f96")
            draw.line((30, 95, 610, 95), fill="#607f96", width=2)
            label(draw, (100, 126), "Device report")
        else:
            draw.rounded_rectangle((212, 54, 428, 281), 12, fill="#dbe8f2", outline="#607f96")
            label(draw, (265, 201), "Status")
        if point:
            left, top, _, _ = target
            draw.rounded_rectangle(target, 5, fill="#176856" if enabled else "#637384")
            label(draw, (left + 8, top + 7), "Details", 19, "white")
        save_image(image, f"ui-{name}.png")


def make_overlays():
    cases = json.loads((ROOT / "data" / "box_examples.json").read_text(encoding="utf-8"))
    for name, case in cases.items():
        width, height = case["size"]
        x, y, w, h = case["reference_xywh"]
        target = (x, y, x+w, y+h)
        px1, py1, px2, py2 = case["jev_xyxy_norm"]
        prediction = (px1*width, py1*height, px2*width, py2*height)
        image, draw = card(f"{name} / GEOMETRY ONLY")
        offset_x = min(target[0], prediction[0])
        offset_y = min(target[1], prediction[1])
        span_x = max(target[2], prediction[2]) - offset_x
        span_y = max(target[3], prediction[3]) - offset_y
        scale = min(410 / span_x, 170 / span_y)

        def project(box):
            x1, y1, x2, y2 = box
            return tuple((value-offset)*scale + start for value, offset, start in (
                (x1, offset_x, 90), (y1, offset_y, 68), (x2, offset_x, 90), (y2, offset_y, 68)
            ))

        draw.rectangle(project(target), outline="#087759", width=3)
        l, t, r, b = project(prediction)
        draw.rectangle((l, t, r, b), outline="#8e2e69", width=3)
        cx, cy = (l+r)/2, (t+b)/2
        draw.ellipse((cx-4, cy-4, cx+4, cy+4), fill="#8e2e69")
        label(draw, (24, 262), "Reference", 18, "#087759")
        label(draw, (170, 262), "Jev Box + center", 18, "#8e2e69")
        save_image(image, f"geometry-{name}.png")


def lesson():
    return [
        intro("M2b · 找到了按钮，为什么还会点错？", "在 desktop、web、mobile 上练习九宫格、候选点击和自由框。全册只处理示意图和数字。"),
        SHOW_IMAGE,
        md("""## 先作答：在三个画面上找 Details

        画布 640 × 300，左上为原点。把画布均分成三列、三行，从左上到右下编号 1–9。
        对每个平台先记目标中心所在的格号，再从给定候选点选择一个。手机缺少足够证据时可以停下来。
        这里是自制题，格子和真值框在揭晓后才出现。"""),
        code("""
            for platform in ("desktop", "web", "mobile"):
                show(f"ui-{platform}.png")
        """),
        md("""| 平台 | 选项 A | 选项 B | 选项 C | 选项 D |
        |---|---|---|---|---|
        | desktop | (167, 217) | (373, 138) | (85, 78) | (478, 204) |
        | web | (251, 201) | (310, 86) | (490, 135) | (95, 95) |
        | mobile | (215, 250) | (310, 94) | (345, 211) | (455, 96) |

        自由框练习：不给候选点时，先写出手机 Details 的像素左、上、右、下四条边。"""),
        code("""
            guesses = {}  # 例如 {"desktop": (格号, "A")}，补全三个平台
            mobile_box = None  # 换成你在图中量出的 (left, top, right, bottom)
        """),
        md("""## 揭晓：同一位置，三个问题

        九宫格只检查粗略区域。四选一只评价给定选项，正式应用要独立生成候选、估计覆盖，
        还要留“无可用候选”。旧四选一把目标中心放进选项，另三点可能在空白处。
        隐去候选后，60/60 的历史命中率无法用作自由定位的预期。"""),
        code("""
            from grounding import (center, contains, disposition, grid_region, iou,
                                   normalized_to_pixels, normalize_candidate, pixels_to_normalized)

            points = {"desktop": (167, 217), "web": (490, 135), "mobile": (310, 94)}
            correct = {key: (grid_region(point, 640, 300), letter)
                       for (key, point), letter in zip(points.items(), "ACB")}
            for key, answer in correct.items():
                print(key, "参考", answer, "你的作答", guesses.get(key, "未填写"))
        """),
        code("""
            from PIL import Image as PILImage, ImageDraw

            mobile_reference = (253, 75, 369, 112)
            image = PILImage.open(LAB_DIR / "assets" / "ui-mobile.png")
            overlay = ImageDraw.Draw(image)
            for x in (213, 427):
                overlay.line((x, 0, x, 300), fill="#67748a", width=1)
            for y in (100, 200):
                overlay.line((0, y, 640, y), fill="#67748a", width=1)
            overlay.rectangle(mobile_reference, outline="#a12368", width=2)
            display(image)
            print("参考归一化框", pixels_to_normalized(mobile_reference, 640, 300))
            if mobile_box is not None:
                normalized = pixels_to_normalized(mobile_box, 640, 300)
                print("你的归一化框", normalized, "IoU", round(iou(mobile_box, mobile_reference), 3))
        """),
        md("""## 历史对照：pc-12 与 web-11

        两题的九宫格和候选点，三家均命中。pc-12 的正确区域是左下，
        web-11 是右中。下图是按历史数值重画的等比局部几何示意，未使用原始截图。
        图中紫点是 Jev 框中心，绿色框为人工参考。框与点仅用于计算。
        Box 是 Jev 图像定位扩展。[第二章 Box 入门](../02_核心概念/07_box定位.ipynb)
        """),
        code("""
            import json

            examples = json.loads((LAB_DIR / "data" / "box_examples.json").read_text(encoding="utf-8"))
            for name, case in examples.items():
                width, height = case["size"]
                x, y, w, h = case["reference_xywh"]
                target = (x, y, x+w, y+h)
                predicted = normalized_to_pixels(case["jev_xyxy_norm"], width, height)
                point = center(predicted)
                show(f"geometry-{name}.png")
                print(name, "中心", tuple(round(v, 1) for v in point),
                      "是否命中", contains(target, point), "IoU", round(iou(target, predicted), 3))
                if name == "pc-12":
                    print("距参考框左边沿", round(x - point[0], 1), "像素")
        """),
        md("""还原坐标时先把 0–1 的 Box 坐标乘以处理后图像的宽高。
        按预处理记录减去补白偏移，再按原始尺寸与实际缩放后尺寸的比率还原。
        候选点使用另一套 0–1000 刻度。超边界、退化框或落进补白的结果交给人工核查。
        中心落在框内也无法证明整个框吻合，用 IoU 单独量重叠面积。"""),
        code("""
            from grounding import undo_letterbox

            box = normalized_to_pixels((0.25, 0.375, 0.75, 0.625), 800, 800)
            original = undo_letterbox(box, (400, 200), (800, 800), (800, 400), (0, 200))
            print("像素框", box, "还原后", original)
            print("手机候选 B 的 0–1000 坐标", normalize_candidate(points["mobile"], 640, 300))
        """),
        md("""| 历史任务（2026-12-17） | Jev 1.16 | GPT-6 Luna | Gemini Decision 2 |
        |---|---:|---:|---:|
        | 九宫格（pc / web / mobile，每组 20） | 46/60 | 37/60 | 48/60 |
        | 候选点击（click_pc / click_web / click_mobile，每组 20） | 60/60 | 57/60 | 60/60 |
        | 自由框中心命中 | 51/60 | 未测 | 未测 |
        | 自由框 IoU ≥ 0.5 | 23/60 | 未测 | 未测 |

        模型结果只是坐标和判分记录。真实操作成功率无测量。"""),
        md("""## 新增失败练习：目标缺失、按钮禁用

        看两个原创屏幕，分别写下 stop 或 review。若目标缺失，流程停止。
        若图中控件禁用，或无法验证可用性，流程转人工。这两项不计入历史 60 题。"""),
        code("""
            show("ui-missing.png")
            show("ui-disabled.png")
        """),
        code("""
            print("目标缺失", disposition(False, None, None, 640, 300))
            print("按钮禁用", disposition(True, False, points["mobile"], 640, 300))
        """),
    ]


if __name__ == "__main__":
    make_ui()
    make_overlays()
    write_notebook("M2b_ComputerUse.ipynb", lesson())
