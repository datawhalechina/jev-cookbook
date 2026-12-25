# Box（图像定位）

> Box 是一种 System One 问题类型，用于找出某个目标在图像中的位置，返回目标外接矩形的四条归一化边界坐标。

<Note>
  **Dreamer-ready（实验阶段）。** 图像与 Box 问题尚未达到官方生产标准，当前适合原型验证与探索。请求格式、返回字段与限制可能随版本调整，准确率也会随模型迭代变化。
</Note>

使用图像或 Box 问题时，每次请求都必须携带请求头 `TypeSafe-Danger-Zone-Images: true`，详见[开启图像功能](/images#开启图像功能)。Box 问题需要 **Jev 1.14 及以上版本**（如 `jev-1.16.0` 或 `jev-1.14.0`）。

当你需要知道某个目标在图像中的位置时使用 Box：台面上的马克杯、扫描表单上的签名、门口的人。答案是一个尽可能紧凑的矩形（bounding box），由四条边界描述。每条边界都是相对于图像宽或高的 0–1 比例，原点在左上角：`left`、`right` 是宽度比例，`top`、`bottom` 是高度比例，因此同一答案可直接用于任意分辨率。

![Box 归一化边界框坐标示意图：左上角为 (0, 0)，右下角为 (1, 1)，马克杯外接框 left=0.44、right=0.84、top=0.25、bottom=0.82。](assets/images/images/box-edges.svg)

## 请求结构

Box 问题只包含两个字段，**不接受 `criteria`**：

* `type`：固定为 `"box"`。
* `instructions`：要查找什么目标，以及在哪个图像中查找。不需要写成问句，<code>"the coffee mug in &#96;photo&#96;"</code> 即可。

下面通过 `multipart/form-data` 上传厨房照片并定位马克杯：

```bash theme={null}
curl https://api.typesafe.ai/v1/systemone \
  -H "Authorization: Bearer $TYPESAFE_API_KEY" \
  -H "TypeSafe-Danger-Zone-Images: true" \
  -F 'request={
    "model": "jev-1.16.0",
    "state": {"photo": "6e1d0b7c-kitchen"},
    "assets": {"6e1d0b7c-kitchen": {"type": "image", "part": "kitchen-photo"}},
    "questions": {
      "mug": {"type": "box", "instructions": "the coffee mug in `photo`"}
    }
  };type=application/json' \
  -F 'kitchen-photo=@kitchen.jpg;type=image/jpeg'
```

使用 Base64 JSON 或 Python / JS SDK 上传图像的方式请参见[上传图像](/images#上传图像)。一次请求可以把 Box 与 Choice、Score、Noul 自由混用，所有问题共享同一状态并并行评估。

## 响应结构

```json theme={null}
{
  "model": "jev-1.16.0",
  "answers": {
    "mug": {
      "type": "box",
      "box": {
        "top": 0.25,
        "bottom": 0.82,
        "left": 0.44,
        "right": 0.84
      },
      "confidence": 0.92
    }
  },
  "usage": {"input_tokens": 290, "output_tokens": 21}
}
```

每个 Box 答案包含：

* `type`：固定为 `"box"`。
* `box`：四条边界 `top`、`bottom`、`left`、`right`，取值均在 0 到 1 之间，且满足 `left < right`、`top < bottom`。
* `confidence`：0 到 1 之间的数值，越高表示模型对该位置越确信。

## 读取与裁剪 Box

画框或裁剪时，将四条边界分别乘以图像像素宽度或高度：

```python theme={null}
from PIL import Image

image = Image.open("kitchen.jpg")
width, height = image.size
mug = response["answers"]["mug"]
edges = mug["box"]

box = (
    round(edges["left"] * width),
    round(edges["top"] * height),
    round(edges["right"] * width),
    round(edges["bottom"] * height),
)
image.crop(box).save("mug.jpg")
```

### 使用置信度

如何处理低置信度 Box 取决于你的业务场景（官方暂无通用推荐阈值，请用自己的图像集校准）。当 `confidence` 低于阈值时，常见做法有：

* **换用更高分辨率或二次裁剪**：发送更清晰的大图，或按粗略框扩大裁剪后对局部再问一次 Box。
* **裁剪前向外补白（padding）**：若不能裁掉目标任何部分，先将四条边界向外扩张并钳制在 `[0, 1]` 内：

```python theme={null}
PAD = 0.05  # 每侧外扩的图像比例，请按实际数据调整
MIN_CONFIDENCE = 0.6  # 示例阈值，请按实际数据校准

if mug["confidence"] < MIN_CONFIDENCE:
    edges = {
        "left": max(0.0, edges["left"] - PAD),
        "top": max(0.0, edges["top"] - PAD),
        "right": min(1.0, edges["right"] + PAD),
        "bottom": min(1.0, edges["bottom"] + PAD),
    }
```

## 编写 Box 问题的技巧

* **明确指代目标与图像**：<code>"the coffee mug in &#96;photo&#96;"</code> 同时说清找什么、在哪里。多图请求中请用反引号路径指明要搜索哪张图。
* **目标也可以是参考图片**：直接把目标示例图的引用写进 `instructions`：

```json theme={null}
"instructions": "the person in `photo` who matches this badge photo: 9a21c7d3-badge"
```

* **Box 总会返回一个框（搭配伴随 Noul）**：没有「未找到」返回值——目标不存在时依然会返回四个边。请在同一次请求里配一个询问目标是否存在的 [Noul](/primitives/noul)（即[伴随 Noul](/patterns/companion-noul)），概率低时忽略 Box：

```json theme={null}
"questions": {
  "mug_visible": {"type": "noul", "instructions": "Is there a coffee mug in `photo`?"},
  "mug": {"type": "box", "instructions": "the coffee mug in `photo`"}
}
```

* **一题一框**：Box 每次只定位一个目标。要找多个不同物体，就在同一请求里各问一个 Box；可能出现多个同类物体时，尽量用语言唯一指定（如 <code>"the mug nearest the sink in &#96;photo&#96;"</code>），或配一个 `none / one / several` 的 Choice，命中 `several` 时切块重试。
* **先定位区域再找小目标**：超大图里几十像素宽的小目标容易漏检。可先用 Choice 在分块图里选出目标所在区域，再对该块提问 Box 并把坐标换算回整图。
