# 区域端点（Regional endpoints）

> 选择自动就近路由，或将 API 请求处理限定在美国境内。

## 自动路由（默认）

默认端点 `api.typesafe.ai` 会根据你的位置和当前服务负载自动选择处理区域，不保证连续请求都在同一区域处理。

## 区域锁定端点

如果你的组织有数据驻留要求，可使用区域锁定端点。美国端点 `api.us.typesafe.ai` 仅在美国境内处理请求，费率为适用[模型单价](/models#当前模型)的 **1.1×**。

| API 基础 URL | 处理区域 | 价格倍率 |
| :- | :- | :- |
| `https://api.typesafe.ai` | 自动（Automatic） | `1×` |
| `https://api.us.typesafe.ai` | 仅限美国（United States only） | `1.1×` |

## 配置仅限美国处理

将 API 基础 URL 设为 `https://api.us.typesafe.ai`，请求路径和请求体保持不变：

<CodeGroup>
  ```bash cURL theme={null}
  curl https://api.us.typesafe.ai/v1/systemone \
    -H "Authorization: Bearer $TYPESAFE_API_KEY" \
    -H "Content-Type: application/json" \
    -d '{
      "model": "jev-latest",
      "state": "Our API integration started returning 500 errors about 20 minutes ago.",
      "questions": {
        "is_urgent": {
          "type": "noul",
          "instructions": "Does the message convey urgency or time-sensitivity?"
        }
      }
    }'
  ```

  ```python Python theme={null}
  from typesafe_sdk import Noul, TypeSafeClient

  with TypeSafeClient(base_url="https://api.us.typesafe.ai") as client:
      response = client.system_one(
          state="Our API integration started returning 500 errors about 20 minutes ago.",
          questions={
              "is_urgent": Noul(
                  instructions="Does the message convey urgency or time-sensitivity?",
              ),
          },
      )
      print(response.nouls["is_urgent"].noul)
  ```

  ```typescript JavaScript theme={null}
  import { noul, TypeSafeClient } from "@typesafe-ai/sdk";

  const client = new TypeSafeClient({
    baseURL: "https://api.us.typesafe.ai",
  });

  const response = await client.systemOne({
    state: "Our API integration started returning 500 errors about 20 minutes ago.",
    questions: {
      is_urgent: noul("Does the message convey urgency or time-sensitivity?"),
    },
  });

  console.log(response.answers.is_urgent.noul);
  ```
</CodeGroup>

Python 和 JavaScript SDK 均支持通过环境变量统一配置（显式传入 `base_url` / `baseURL` 会覆盖环境变量）：

```bash theme={null}
export TYPESAFE_BASE_URL="https://api.us.typesafe.ai"
```
