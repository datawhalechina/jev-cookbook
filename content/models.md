# Models

Jev 是 TypeSafe 的旗舰模型，也是首个 [System One 模型](/concepts/system-one)。本页上的每个模型都由同一个端点 `POST /v1/systemone` 提供服务。请求的 `model` 字段选择由哪个模型处理调用；完整的请求结构参见 [API 参考](/api)。

## 当前模型

截至 2026-12-23 官方模型页快照，各版本主要规格如下（以服务端当前返回为准）。[TypeSafe 当前模型](https://docs.typesafe.ai/models)

| 项目 | Jev 1.16（首个 LTSafe） | Jev 1.14 | Jev 1.13 |
|---|---|---|---|
| 模型 ID | `jev-1.16.0` | `jev-1.14.0` | `jev-1.13.0` |
| 支持期限 | 长期支持至 2028-12-16（退役前至少提前 12 个月通知） | 未随 1.16 退役 | 未随 1.16 退役 |
| 标准价（美元 / 百万输入 token） | 0.042 | 0.042 | 0.042 |
| 默认上下文 | 请求 64k / 单问题 32k | 请求 64k / 单问题 32k | 请求 64k / 单问题 32k |
| 扩展上下文（需请求头） | 请求 262k / 单问题 262k | 请求 262k / 单问题 262k | 请求 262k / 单问题 262k |
| 输入 | 文本、PNG/JPEG | 文本、PNG/JPEG | 文本、PNG/JPEG |
| 问题类型 | Choice、Score、Noul、Box | Choice、Score、Noul、Box | Choice、Score、Noul |

* **价格与区域端点**：按输入 token 计费，输出 token 免费。截至 `2026-12-31`（UTC），`jev-1.16.0` 首发促销价为每百万输入 token `0.021` 美元，`2027-01-01 00:00 UTC` 起恢复标准价 `0.042` 美元。使用美国限定区域端点 `api.us.typesafe.ai` 时，按适用费率的 `1.1` 倍计费。
* **长上下文开关**：三个版本默认均限制为每个请求 64k token、单个问题连同 `state` 32k token。需要更长输入时，为请求添加 `TypeSafe-Danger-Zone-Long-Context: true` 请求头，可将两项上限均提升至 `262k`；超长输入可能变慢或降低准确率。
* **输入**：可为字符串、JSON 对象或数组，也可引用 PNG/JPEG。图像与 Box 请求需显式启用 `TypeSafe-Danger-Zone-Images: true`。音频、视频和原生 PDF 可先提取文本、关键帧或页图，再按接口认可的形态输入。[状态](/concepts/state) · [图像协议](https://docs.typesafe.ai/images)。
* **Box**：自 Jev 1.14 起支持，给出图像坐标中的矩形与 `confidence`。框可供定位和裁剪，应用负责检查尺寸、补白、坐标系与操作权限。[Box 协议](https://docs.typesafe.ai/primitives/box)。
* **速率限制**：以当前服务端文档与工作区配置为准。超过限额会返回 `429 Too Many Requests`。[处理速率限制](/api#handling-rate-limits)。
* **长期支持（LTSafe）**：`jev-1.16.0` 于 2026-12-16 发布，是首个长期支持版本，至少支持至 `2028-12-16`。长期支持不保证每次推理输出逐位相同，也不保证实验性请求头接口长期不变。
* **历史版本**：早期语料、上下文和效果可在 [Jev 1.13 的参差之处](/model-jaggedness/jev-1.13)查阅。

## 别名

别名是解析为带版本号模型 ID 的模型名称。像其他名称一样把它填入 `model` 字段即可。

| 别名          | 指向         | 含义                                                                                                                          |
| :------------ | :----------- | :---------------------------------------------------------------------------------------------------------------------------- |
| `jev-latest` | `jev-1.14.0` | TypeSafe 稳定别名，SDK 默认。 |
| `jev-preview` | `jev-1.16.0` | 当前预览别名。无预览时跟随稳定别名。 |

上表记录 2026-12-23 的官方别名快照。以服务端当前返回为准。

新版本发布时别名会随之前移，因此即使你这边没有任何改动，它背后的答案也可能变化。响应的 `model` 字段会报告实际作答的带版本 ID，方便你记录每个结果由哪个模型产生。如果你已针对特定版本调好了置信度阈值，请固定使用该版本的 ID 而不是别名，并按你自己的节奏迁移到新版本。

## 定制 Jev

Jev 不会用客户数据做微调或 LoRA 适配。它通过 [RLCD](/introduction/machine-learning-primer) 训练以返回经过校准的判断，所有账户共用同一套权重。你通过请求来塑造它针对你的领域的答案，而不是通过每个账户独立的权重：

* 把你的专有内容、数据记录和参考资料放进 `state` 字段。参见 [State](/concepts/state)。
* 在每个问题的 `instructions` 和 `criteria` 中编码你的领域规则和边界情况。参见[如何使用 TypeSafe 构建](/concepts/how-to-build-with-system-one)和[进阶：结构](/primitives/advanced)。
* 把宽泛的判断拆解为原子问题，并在代码中组合输出。参见[组合评分](/patterns/composite-scoring)，以及[AutoResearch 实战指南](/cookbooks/autoresearch_feature_discovery)——其中介绍了如何基于 Jev 的概率训练下游经典模型。

## 语言支持

Jev 接受自然语言文本。英语是主要训练语言，也是目前准确率最高的语言。其他语言（包括中日韩文字）可以处理但效果不一；在把 Jev 用于非英语工作负载之前，请先在自己的内容上测试，并在路由时密切关注 [Confidence](/confidence)。

## 数据处理

Jev 不会在客户请求或响应上训练。数据处理协议、隐私政策以及面向企业客户的零数据留存（ZDR）详情参见 [Legal](/legal)。

## 列出模型

`GET /v1/models` 返回你的账户可以在 `model` 字段中填写的名称，并附带各自的描述和发布日期。它目前列出的是别名。像 `jev-1.13.0` 这样的带版本 ID 无论是否出现在列表中，`model` 字段都接受。

<CodeGroup>
  ```bash cURL theme={null}
  curl https://api.typesafe.ai/v1/models \
    -H "Authorization: Bearer $TYPESAFE_API_KEY"
  ```

  ```python Python theme={null}
  from typesafe_sdk import TypeSafeClient

  with TypeSafeClient() as client:
      for model in client.models.list().models:
          print(model.name, model.release_date, model.description)
  ```

  ```typescript JavaScript theme={null}
  import { TypeSafeClient } from "@typesafe-ai/sdk";

  const client = new TypeSafeClient();
  const models = await client.models.list();
  for (const model of models) {
    console.log(model.name, model.release_date, model.description);
  }
  ```
</CodeGroup>

<ResponseField name="models" type="array" required>
  每个模型或别名对应一个条目。

  <Expandable title="属性">
    <ResponseField name="name" type="string" required>
      模型 ID 或别名，即 `model` 字段接受的值。
    </ResponseField>

    <ResponseField name="description" type="string" required>
      该模型的用途。
    </ResponseField>

    <ResponseField name="release_date" type="string" required>
      模型或别名的发布时间。
    </ResponseField>
  </Expandable>
</ResponseField>

完整的方法签名参见 [Python](/sdk/python/api/clients/sync#typesafe_sdk.Models.list) 和 [JavaScript](/sdk/javascript/api/interfaces/Models) SDK 参考。
