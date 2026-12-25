# 图像输入（Images）

> 在 System One 请求的 `state`、`instructions` 和 `criteria` 中发送 PNG / JPEG 图像。

<Note>
  **Dreamer-ready（实验阶段）。** 图像与 Box 问题尚未达到官方生产标准，当前适合原型验证与探索。请求格式、返回字段与限制可能随版本调整，准确率也会随模型迭代变化。
</Note>

在 System One 请求中，凡是能放文本的地方几乎都能放图像：`state`、问题的 `instructions`，以及问题的 `criteria`。所有四种问题类型都接受图像，[Box](/primitives/box) 还专门用于返回目标在图像中的位置。

![System One 图像请求结构解剖图：请求体中 state、instructions 和 criteria 通过引用键指向顶层 assets 映射中的图像文件。](assets/images/images/images-anatomy.svg)

## 开启图像功能

图像和 [Box](/primitives/box) 默认关闭。含图像或 Box 的**每个请求**都必须携带以下 HTTP 请求头：

```http theme={null}
TypeSafe-Danger-Zone-Images: true
```

## 在请求中发送图像

每张图像只在请求顶层 `assets` 映射中登记一次，键是引用字符串。把该引用字符串写进 `state`、`instructions` 或 `criteria`（既可作为完整字段值，也可嵌在句子中），模型会在对应位置收到图像。

```json theme={null}
{
  "model": "jev-1.16.0",
  "state": {
    "photo": "a3f1c2e8-found"
  },
  "assets": {
    "a3f1c2e8-found": {"type": "image", "format": "jpg", "data_base64": "/9j/4AAQSkZJRg..."},
    "77b0d4a1-poster": {"type": "image", "format": "jpg", "data_base64": "/9j/4AAQSkZJRg..."}
  },
  "questions": {
    "same_dog": {
      "type": "noul",
      "instructions": "Is the dog in `photo` the same dog as in this picture: 77b0d4a1-poster?"
    },
    "has_collar": {
      "type": "noul",
      "instructions": "Is the dog in `photo` wearing a collar?"
    },
    "coat": {
      "type": "choice",
      "instructions": "What is the coat of the dog in `photo` like?",
      "criteria": {
        "short": "Short and smooth.",
        "long": "Long or feathered.",
        "curly": "Curly or wiry."
      }
    }
  }
}
```

Jev 1.16、Jev 1.14 与 Jev 1.13 均支持图像；[Box](/primitives/box) 需要 Jev 1.14 及以上版本。Jev 1.16 进一步强化了视觉保真度与多图对比能力。

### Asset 字段

* **`assets`**（`map<string, Asset>`）：按引用键存放请求中的图像，每个键都必须在 `state`、`instructions` 或 `criteria` 中至少出现一次。
* **`type`**：可选，若传入则必须为 `"image"`。
* **`part`**：`multipart/form-data` 请求中对应的文件分片名。
* **`data_base64`**：标准 Base64 编码字符串（带 `=` 填充、无换行、无 `data:` 前缀）。若同时给出 `part` 与 `data_base64`，服务端优先使用 `part`。
* **`format`**：`"png" | "jpg" | "jpeg"`（小写）。传 `data_base64` 时必填，传 `part` 时可选。

### 引用键规则

引用键按纯文本子串替换——若键太短（例如 `cat`），可能误匹配 `category`。最安全的做法是为每次请求中的每张图生成 UUID。

* **每个 asset 都必须被引用**，未引用的 asset 会返回 `400`。
* **完整字符串优先匹配**；长文本中按从左到右不重叠替换。
* **每次引用都会向模型再放入一份图像**：文件只上传一次，但引用几次就占用几份展开后请求体积与 token。
* **对象键不会被替换**：Choice 选项名、问题 ID 等键保持纯文本。若想用图定义选项，请把引用放在选项的值/描述里。
* **键长限制**：单个键不超过 1,024 UTF-8 字节，整次请求所有键总计不超过 65,536 字节，且不得为空或纯空白。

## 上传图像

使用新版 Python 或 JavaScript SDK 时，只需把图像对象直接放进内容里，SDK 会自动生成引用并走 multipart 上传：

<CodeGroup>
  ```python Python theme={null}
  from pathlib import Path
  from typesafe_sdk import Choice, Image, Noul, TypeSafeClient

  with TypeSafeClient() as client:
      result = client.system_one(
          state={"door": Image(Path("door-camera.jpg"))},
          questions={
              "person_present": Noul(instructions="Is there a person in `door`?"),
              "carrying": Choice(
                  instructions="What is the person in `door` carrying?",
                  criteria={
                      "package": "A box or parcel.",
                      "bag": "A bag of groceries or shopping.",
                      "nothing": "Empty hands.",
                  },
              ),
          },
          extra_headers={"TypeSafe-Danger-Zone-Images": "true"},
      )
      print(result.answers)
  ```

  ```typescript JavaScript theme={null}
  import { openAsBlob } from "node:fs";
  import { choice, image, noul, TypeSafeClient } from "@typesafe-ai/sdk";

  const client = new TypeSafeClient();
  const door = image(await openAsBlob("door-camera.jpg"));

  const { answers } = await client.systemOne(
    {
      state: { door },
      questions: {
        person_present: noul("Is there a person in `door`?"),
        carrying: choice("What is the person in `door` carrying?", {
          package: "A box or parcel.",
          bag: "A bag of groceries or shopping.",
          nothing: "Empty hands.",
        }),
      },
    },
    { headers: { "TypeSafe-Danger-Zone-Images": "true" } },
  );
  console.log(answers);
  ```
</CodeGroup>

### 通过 HTTP 直传

不走 SDK 时，优先使用 **`multipart/form-data`**（Base64 会让体积膨胀约 1/3，挤占 32 MiB 请求体上限）：

<Tabs>
  <Tab title="Multipart（推荐）">
    首个分片命名为 `request`（`application/json`），其余每个图像独立一个文件分片，并在 `assets.<ref>.part` 指向该分片名：

    ```bash theme={null}
    curl https://api.typesafe.ai/v1/systemone \
      -H "Authorization: Bearer $TYPESAFE_API_KEY" \
      -H "TypeSafe-Danger-Zone-Images: true" \
      -F 'request={
        "model": "jev-1.16.0",
        "state": {"door": "a3f1c2e8-door"},
        "assets": {"a3f1c2e8-door": {"type": "image", "part": "door-photo"}},
        "questions": {
          "person_present": {"type": "noul", "instructions": "Is there a person in `door`?"}
        }
      };type=application/json' \
      -F 'door-photo=@door-camera.jpg;type=image/jpeg'
    ```

    规则：分片名唯一且非空（`request` 保留）；每个图像分片 MIME 仅限 `image/png`、`image/jpeg`、`image/jpg`、`application/octet-stream` 或留空；每个分片与 `assets` 条目必须一一对应。
  </Tab>

  <Tab title="Base64 JSON">
    ```python theme={null}
    import base64, os, uuid, requests

    def image_asset(path: str) -> tuple[str, dict]:
        fmt = "png" if path.lower().endswith(".png") else "jpg"
        with open(path, "rb") as f:
            data = base64.b64encode(f.read()).decode("ascii")
        return str(uuid.uuid4()), {"type": "image", "format": fmt, "data_base64": data}

    photo_key, photo = image_asset("door-camera.jpg")
    resp = requests.post(
        "https://api.typesafe.ai/v1/systemone",
        headers={
            "Authorization": f"Bearer {os.environ['TYPESAFE_API_KEY']}",
            "TypeSafe-Danger-Zone-Images": "true",
        },
        json={
            "model": "jev-1.16.0",
            "state": {"door": photo_key},
            "assets": {photo_key: photo},
            "questions": {
                "person_present": {"type": "noul", "instructions": "Is there a person in `door`?"},
            },
        },
    )
    print(resp.json()["answers"])
    ```
  </Tab>
</Tabs>

## 图像可以放在哪里

* **`state`**：作为被评估材料供所有问题共享（可混放多帧画面与结构化 JSON，按路径如 `` `frames[2].frame` `` 引用）。多个问题共用同一张图时，放进 `state` 一次最省 token。
* **`instructions`**：仅随该问题发送，适合「把待检图和某张工牌/商品参考图对比」。
* **`criteria`**：为 Choice 选项、Score 级别或 Noul `true/false` 提供示例图（既可纯图，也可混排 `description` + `examples` 数组）。

## 常用视觉模式

| 模式 | 做法 | 图像位置 |
| - | - | - |
| 与已知参考图对比 | 问当前照片与参考图是否同一人/物/地点 | 参考图放 `instructions`，待检图放 `state` |
| 用示例图定义选项 | 用 1–几张示例图定义每个 Choice 选项 | `criteria` |
| 检测前后变化 | 传入前一帧或短帧序列，问是否出现移动/变化 | `state` |
| 按需看高清 | 先传缩略图筛选，不确定时再传大图或局部裁剪 | `state` |
| 大图切块检索 | 切分图块作为 Choice 选项逐层缩小目标区域 | `criteria` |
| 目标定位 | 发 [Box](/primitives/box) 问题返回目标边界坐标 | `state`（可选参考图放 `instructions`） |

## 尺寸与体积限制

| 限制项 | 数值（含边界） |
| - | - |
| 格式 | 仅静态 PNG / JPEG（拒绝动图 PNG、WebP、GIF、HEIC） |
| 单文件大小 | ≤ **16 MiB**（Base64 按解码后计算） |
| 单边像素 | 宽高各 **280 – 1568 px** |
| 总像素（宽 × 高） | **78,400 – 2,458,624** |
| 原始请求体 | ≤ **32 MiB**（含 JSON、Base64 与 multipart 边界） |
| 请求内所有图像合计 | ≤ **32 MiB**（按服务端重编码后计算） |
| 引用展开后请求 | ≤ **32 MiB**（每引用一次重复计入） |

超限不会自动缩放，任一图像失败会导致整个请求失败（无部分答案）。

## 预处理建议（Pillow）

服务端会剥离所有 EXIF 元数据且**不自动应用旋转方向**；手机竖拍照片务必先转正像素，并缩放到最长边 ≤ 1568 px、保存为基线（baseline）JPEG：

```python theme={null}
from PIL import Image, ImageOps

with Image.open("photo.jpg") as original:
    img = ImageOps.exif_transpose(original)  # 按 EXIF 把像素转正
    img.thumbnail((1568, 1568))  # 最长边 <= 1568，等比缩小（小图需另行放大或补白）
    img.convert("RGB").save("photo-ready.jpg", "JPEG", quality=90)
```

## 计费与错误码

图像按输入 token 计入 `usage.input_tokens`，**单价与文本相同**，无额外图像附加费。

| 状态码 | 常见原因 |
| - | - |
| `400` | 缺少 `TypeSafe-Danger-Zone-Images: true`；格式非法/动图/损坏；低于最小宽高或像素；存在未引用 asset；multipart 规则违规 |
| `400` | `max_tokens_exceeded`：图像与文本合计超出[上下文长度](/models#上下文长度) |
| `413` | 超过文件大小、最大宽高/像素、请求体、重编码总量、展开体积或引用键长度上限 |
