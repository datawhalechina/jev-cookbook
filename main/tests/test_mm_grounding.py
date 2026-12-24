"""多模态定位：检查坐标还原、半开边界和历史反例。"""
import json
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parents[1] / "MM_多模态决策实验室"
sys.path.insert(0, str(LAB))
from grounding import (center, contains, disposition, grid_region, iou, normalized_to_pixels,
                       normalize_candidate, pixels_to_normalized, undo_letterbox)


def test_grid_and_box_metrics_answer_different_questions():
    data = json.loads((LAB / "data/box_examples.json").read_text(encoding="utf-8"))
    pc = data["pc-12"]
    x, y, w, h = pc["reference_xywh"]
    target = (x, y, x+w, y+h)
    guess = normalized_to_pixels(pc["jev_xyxy_norm"], *pc["size"])
    assert grid_region(center(target), *pc["size"]) == grid_region(center(guess), *pc["size"]) == 7
    assert not contains(target, center(guess))
    assert x - center(guess)[0] == pytest.approx(7.43, abs=0.01)
    assert 0 < iou(target, guess) < 0.5

    web = data["web-11"]
    x, y, w, h = web["reference_xywh"]
    target = (x, y, x+w, y+h)
    guess = normalized_to_pixels(web["jev_xyxy_norm"], *web["size"])
    assert contains(target, center(guess))
    assert iou(target, guess) >= 0.5


def test_crossing_grid_boundary_and_small_target():
    box = (98, 98, 102, 102)
    assert grid_region((99, 99), 300, 300) == 1
    assert grid_region(center(box), 300, 300) == 5
    assert contains(box, (98, 98))
    assert not contains(box, (102, 100))
    assert iou(box, (100, 98, 104, 102)) == pytest.approx(1/3)


def test_roundtrip_with_scaling_and_padding():
    canvas = (800, 800)
    padded = (200, 300, 600, 500)
    normalized = pixels_to_normalized(padded, *canvas)
    assert normalized_to_pixels(normalized, *canvas) == padded
    assert undo_letterbox(padded, (400, 200), canvas, (800, 400), (0, 200)) == (100, 50, 300, 150)
    with pytest.raises(ValueError):
        undo_letterbox((20, 100, 60, 250), (400, 200), canvas, (800, 400), (0, 200))


@pytest.mark.parametrize("box", [(-0.01, 0, .5, .5), (0, 0, 1.01, .5), (0, .5, .5, .5)])
def test_normalized_out_of_bounds_or_degenerate_boxes_are_rejected(box):
    with pytest.raises(ValueError):
        normalized_to_pixels(box, 1568, 882)


def test_candidate_scale_and_business_stop_conditions():
    assert normalize_candidate((320, 150), 640, 300) == (500, 500)
    assert disposition(False, None, None, 640, 300) == "stop"
    assert disposition(True, False, (320, 150), 640, 300) == "review"
    assert disposition(True, True, (640, 300), 640, 300) == "review"
    assert disposition(True, True, (320, 150), 640, 300) == "prepare"
