"""M2B 使用左上原点和半开像素区间，全程只计算坐标。"""
from math import isfinite

Box = tuple[float, float, float, float]
Point = tuple[float, float]


def validate_box(box: Box, width: float, height: float) -> None:
    left, top, right, bottom = box
    if not (0 <= left < right <= width and 0 <= top < bottom <= height):
        raise ValueError("框退化或超出图像边界")


def center(box: Box) -> Point:
    left, top, right, bottom = box
    return (left + right) / 2, (top + bottom) / 2


def contains(box: Box, point: Point) -> bool:
    left, top, right, bottom = box
    x, y = point
    return left <= x < right and top <= y < bottom


def iou(a: Box, b: Box) -> float:
    al, at, ar, ab = a
    bl, bt, br, bb = b
    intersection = max(0, min(ar, br) - max(al, bl)) * max(0, min(ab, bb) - max(at, bt))
    union = (ar - al) * (ab - at) + (br - bl) * (bb - bt) - intersection
    if union <= 0:
        raise ValueError("并集面积必须大于零")
    return intersection / union


def grid_region(point: Point, width: int, height: int) -> int:
    x, y = point
    if not (0 <= x < width and 0 <= y < height):
        raise ValueError("点超出图像边界")
    return 3 * int(3 * y / height) + int(3 * x / width) + 1


def normalized_to_pixels(box: Box, width: int, height: int) -> Box:
    if width <= 0 or height <= 0:
        raise ValueError("图像尺寸必须大于零")
    validate_box(box, 1, 1)
    left, top, right, bottom = box
    return left * width, top * height, right * width, bottom * height


def pixels_to_normalized(box: Box, width: int, height: int) -> Box:
    validate_box(box, width, height)
    left, top, right, bottom = box
    return left / width, top / height, right / width, bottom / height


def undo_letterbox(box: Box, original: tuple[int, int], canvas: tuple[int, int],
                   resized: tuple[int, int], padding: Point) -> Box:
    """还原缩放和补白。resized 与 padding 必须来自图像预处理记录。"""
    width, height = original
    cw, ch = canvas
    rw, rh = resized
    px, py = padding
    if not (min(width, height, rw, rh) > 0 and 0 <= px <= cw - rw and 0 <= py <= ch - rh):
        raise ValueError("缩放尺寸或补白无效")
    validate_box(box, cw, ch)
    left, top, right, bottom = box
    result = ((left - px) * width / rw, (top - py) * height / rh,
              (right - px) * width / rw, (bottom - py) * height / rh)
    validate_box(result, width, height)
    return result


def normalize_candidate(point: Point, width: int, height: int) -> Point:
    """四选一题的 0–1000 刻度与 Box 的 0–1 刻度是不同协议。"""
    x, y = point
    if not (isfinite(x) and isfinite(y) and 0 <= x < width and 0 <= y < height):
        raise ValueError("候选点超出图像边界")
    return x * 1000 / width, y * 1000 / height


def disposition(target_present: bool, enabled: bool | None, candidate: Point | None,
                width: int, height: int) -> str:
    if not target_present:
        return "stop"
    if enabled is not True or candidate is None:
        return "review"
    try:
        normalize_candidate(candidate, width, height)
    except ValueError:
        return "review"
    return "prepare"
