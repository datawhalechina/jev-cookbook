# 模型（Models）

> 可用的 Jev 模型、LTSafe 长期支持、区域端点、上下文长度、速率限制与版本固定策略。

Jev 是 TypeSafe 的旗舰模型，也是首个 [System One 模型](/concepts/system-one)。本页上的每个模型都由同一个端点 `POST /v1/systemone` 提供服务。请求的 `model` 字段决定由哪个模型处理调用；完整请求结构参见 [API 参考](/api)。

## 当前模型

<Note>
  **2026-12-31（UTC）前，Jev 1.16 API 享 5 折优惠。** `jev-1.16.0` 首发促销价为每百万输入 token **`$0.021`**；自 **`2027-01-01 00:00 UTC`** 起自动恢复标准价每百万输入 token **`$0.042`**。输出 token 免费。
</Note>

截至 2026-12-25 官方模型页快照，各版本主要规格如下（以服务端当前返回为准，详见[模型变更日志](/changelog)）：

| 项目 | Jev 1.16 | Jev 1.14 | Jev 1.13 |
| :- | :- | :- | :- |
| 模型 ID | `jev-1.16.0` | `jev-1.14.0` | `jev-1.13.0` |
| 长期支持 | [LTSafe](#长期支持ltsafe)（24 个月） | — | — |
| 标准价（每十亿 / 每百万输入 token） | `$42 / $0.042` | `$42 / $0.042` | `$42 / $0.042` |
| 默认上下文 | 请求 64k / 单问题 32k | 请求 64k / 单问题 32k | 请求 64k / 单问题 32k |
| 扩展上下文（需请求头） | 请求 262k / 单问题 262k | 请求 262k / 单问题 262k | 请求 262k / 单问题 262k |
| 输入 | 文本、图像（PNG/JPEG） | 文本、图像（PNG/JPEG） | 文本、图像（PNG/JPEG） |
| 问题类型 | Choice、Score、Noul、Box | Choice、Score、Noul、Box | Choice、Score、Noul |

* **价格**：按输入 token 计费，输出 token 免费。Btok 表示十亿 token，Mtok 表示百万 token。
* **上下文长度**：同时受单请求上下文和单问题上下文限制，详见[上下文长度](#上下文长度)；提升至 `262k` 请见[长上下文](#长上下文)。
* **输入**：接受纯文本、JSON 对象、文本数组，也可在请求任意位置引用 PNG / JPEG [图像](/images)。目前尚未原生支持音频或视频。参见[状态](/concepts/state)。
* **问题类型**：[Box](/primitives/box) 问题要求 Jev 1.14 或更高版本。

## 长期支持（LTSafe）

**Jev 1.16**（`jev-1.16.0`）是 TypeSafe 首个 **LTSafe** 模型，自 2026-12-16 发布起保证 **24 个月**生命周期，至少支持至 **`2028-12-16`**。

此外，在退役 Jev 1.16 或未来任何 LTSafe 模型前，官方将至少提前 **12 个月**发出通知。

建议[固定模型版本 ID](#固定模型版本)，避免别名切换时影响线上行为。若你已针对特定版本调好了概率或置信度阈值，请在切换前用自己的数据复测。

## 区域端点

默认端点 `api.typesafe.ai` 会根据你的位置和当前负载自动选择处理区域，连续请求可能落入不同区域。

如需仅限美国境内处理，请使用 `api.us.typesafe.ai`，费率为适用模型价格的 **1.1×**。配置示例参见[区域端点](/api/regional-endpoints)。

## 上下文长度

Jev 只读取一次 `state`，并针对它并行评估所有问题。每个请求必须同时满足两项上下文限制：

* **单请求上下文（`per_request_context`）**：`state` 加上所有问题的总和。
* **单问题上下文（`per_question_context`）**：`state` 加上任意单个问题的总和。

请求中的问题数量没有单独上限，只要同时满足以上两项限制即可。参见[投机式扇出](/patterns/fan-out)以及[模型已知短板](/model-jaggedness)。

### 长上下文

长上下文默认关闭，支持 Jev 1.16、Jev 1.14 与 Jev 1.13，属于实验性 opt-in（Danger Zone）能力。为需要长上下文的请求携带请求头 `TypeSafe-Danger-Zone-Long-Context: true`，即可将两项上限同时提升至 **262k token**；不带请求头时维持默认 `64k / 32k` 限制。

```bash theme={null}
curl https://api.typesafe.ai/v1/systemone \
  -H "Authorization: Bearer $TYPESAFE_API_KEY" \
  -H "Content-Type: application/json" \
  -H "TypeSafe-Danger-Zone-Long-Context: true" \
  -d '{
    "model": "jev-latest",
    "state": "<a long contract, transcript, or record>",
    "questions": {
      "has_termination_clause": {
        "type": "noul",
        "instructions": "Does the `state` include a clause that lets either party end the agreement early?"
      }
    }
  }'
```

长上下文按相同的输入 token 单价计费。请求头只负责放宽上限：未超过默认限制的请求带不带结果一致。Jev 1.16 改善了长上下文表现，但输入越长仍可能变慢或准确率下降。

## 速率限制

速率限制按组织配置，可在[开发者控制台](https://console.typesafe.ai/rate-limits)查看当前限额。

限额按每秒 token 数（TPS）和每秒请求数（RPS）计量，超限会返回 `429 Too Many Requests`。[客户端 SDK](/sdk) 默认会执行指数退避重试，并在响应包含 `retry-after` 头时遵循它。直接调用 HTTP API 时请参见[处理速率限制](/api#处理速率限制)。

企业与自定义方案可申请更高限额，参见[提额申请表](https://support.typesafe.ai/forms/rate-limit-increase-request)。

## 别名

别名是解析为带版本号模型 ID 的名称，填入 `model` 字段即可使用。

| 别名 | 当前指向 | 含义 |
| :- | :- | :- |
| `jev-latest` | `jev-1.14.0` | 最新稳定版别名，也是客户端 SDK 的默认值。 |
| `jev-preview` | `jev-1.16.0` | 当前预览别名；无预览版本时跟随 `jev-latest`。 |

上表记录 2026-12-25 官方别名快照，请以服务端当前返回为准。

新版本发布时别名会随之前移，即使代码未改动，回答分布也可能变化。响应的 `model` 字段会报告实际作答的带版本 ID，方便记录和追溯。

### 固定模型版本

生产环境中建议直接传入带版本 ID（例如 `jev-1.16.0`），尤其是已针对特定版本校准概率或置信度阈值时：

<CodeGroup>
  ```bash cURL theme={null}
  curl https://api.typesafe.ai/v1/systemone \
    -H "Authorization: Bearer $TYPESAFE_API_KEY" \
    -H "Content-Type: application/json" \
    -d '{
      "model": "jev-1.16.0",
      "state": "My card was charged twice.",
      "questions": {
        "billing": {
          "type": "noul",
          "instructions": "Is this message about billing?"
        }
      }
    }'
  ```

  ```python Python theme={null}
  from typesafe_sdk import Noul, TypeSafeClient

  with TypeSafeClient(model="jev-1.16.0") as client:
      response = client.system_one(
          state="My card was charged twice.",
          questions={
              "billing": Noul(instructions="Is this message about billing?"),
          },
      )
      print(response.model, response.nouls["billing"].noul)
  ```

  ```typescript JavaScript theme={null}
  import { noul, TypeSafeClient } from "@typesafe-ai/sdk";

  const client = new TypeSafeClient({ defaultModel: "jev-1.16.0" });
  const response = await client.systemOne({
    state: "My card was charged twice.",
    questions: {
      billing: noul("Is this message about billing?"),
    },
  });
  console.log(response.model, response.answers.billing.noul);
  ```
</CodeGroup>

你也可以在环境变量中设置 `TYPESAFE_DEFAULT_MODEL="jev-1.16.0"`，让 Python 与 JavaScript SDK 默认固定到该版本。

## 定制 Jev

Jev 不会用客户数据做微调或 LoRA 适配。它通过 [RLCD](/introduction/machine-learning-primer) 训练以返回经过校准的判断，所有账户共用同一套权重。你通过请求内容来塑造它在你业务中的表现：

* 把专有内容、数据记录与参考资料放进 `state` 字段，参见[状态](/concepts/state)。
* 在每个问题的 `instructions` 和 `criteria` 中写清领域规则与边界条件，参见[如何用 TypeSafe 构建](/concepts/how-to-build-with-system-one)与[进阶：结构](/primitives/advanced)。
* 把宽泛判断拆成原子问题，在代码中组合结果，参见[组合评分](/patterns/composite-scoring)与[自动研究特征发现](/cookbooks/autoresearch_feature_discovery)。

## 语言支持

Jev 接受自然语言文本。英语是主要训练语言，目前准确率最高。其他语言（包括中日韩文字）也可处理但效果存在差异；在非英语生产场景使用前，请先用自己的数据测试，并重点观察[置信度](/confidence)与概率分布。

## 数据处理

Jev 不会使用客户请求或响应进行训练。数据处理协议、隐私政策及企业级零数据留存（ZDR）详情请参见[法律条款](/legal)。

## 列出模型

`GET /v1/models` 返回账户可在 `model` 字段填写的名称、描述和发布日期（目前主要列出别名）。像 `jev-1.16.0`、`jev-1.14.0` 这样的带版本 ID 无论是否出现在列表中，`model` 字段都会接受。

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

完整方法签名参见 [Python](/sdk/python/api/clients/sync#typesafe_sdk.Models.list) 和 [JavaScript](/sdk/javascript/api/interfaces/Models) SDK 参考。
