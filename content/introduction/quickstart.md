# 快速开始

> 5 分钟上手 Jev。

本指南涵盖四种使用 Jev（TypeSafe 的 [System One 模型](/concepts/system-one)）的方式：[编写代码调用 SDK](#编写代码发起第一个请求)、[直接调用 HTTP API](#调用-http-api)、[使用 Agent 技能氛围编程](#氛围编程agent-技能)，以及[在浏览器 Playground 在线试用](#在线试用playground)。

先前往 [TypeSafe 控制台](https://console.typesafe.ai/keys) 获取 API 密钥。

## 高效使用 Jev 的最小必备知识

每次调用 Jev 都会发送一个请求，由 [state（状态）](/concepts/state)（简单字符串或结构化对象，均可包含[图像](/images)）与一组 [questions（问题）](/primitives) 组成，并为每个问题返回一个答案：

```mermaid actions={true} theme={null}
%%{init: {"fontFamily": "Inter, sans-serif", "flowchart": {"rankSpacing": 35, "wrappingWidth": 300, "subGraphTitleMargin": {"top": 12, "bottom": 12}}}}%%
flowchart LR
    doc["state<br/>输入文本、对象或图像"]
    quest["questions<br/>你想判断的内容"]

    subgraph call["一次 Jev 调用"]
        direction LR
        doc --> api["TypeSafeClient<br/>.system_one()"]
        quest --> api
    end

    api --> ans["answers<br/>每个问题一个结构化结果"]
```

Jev 支持以下四种问题类型（即原语）：

| 问题类型 | 目标 | 返回 |
| - | - | - |
| [Choice](/primitives/choice) | 从列表中选择一个选项 | `choice`, `probabilities`, `confidence` |
| [Score](/primitives/score) | 按量规为状态打分 | `score`, `probabilities`, `confidence` |
| [Noul](/primitives/noul) | 这句话是否为真？ | `noul`（0–1） |
| [Box](/primitives/box) | 目标在这张图像的哪里？ | `box`（`top`, `bottom`, `left`, `right`）, `confidence` |

## 氛围编程：Agent 技能

把 Jev 接入项目最快的方式，是给编码智能体安装 TypeSafe 技能，让它帮你完成集成代码。

1. 使用 Claude Code 插件或 `npx skills add typesafe-ai/skills --skill typesafe-ai` **[安装 TypeSafe 技能](/agent-skill#installation)**。你也可以[在 GitHub 上阅读 SKILL.md](https://github.com/typesafe-ai/skills/blob/main/skills/typesafe-ai/SKILL.md)。

<Tabs>
  <Tab title="Claude Code">
    在终端中运行以下两条命令：

    ```bash theme={null}
    claude plugin marketplace add typesafe-ai/skills
    claude plugin install typesafe@typesafe-ai
    ```
  </Tab>

  <Tab title="其他 agent">
    ```bash theme={null}
    npx skills add typesafe-ai/skills --skill typesafe-ai
    ```

    出现提示时选择你的 agent。安装默认只作用于当前项目；添加 `-g` 可全局安装。
  </Tab>

  <Tab title="复制到你的 agent">
    把这段提示词粘贴给你的编码 agent：

    ```text wrap theme={null}
    Install the TypeSafe skill. If you're in Claude Code, run `claude plugin marketplace add typesafe-ai/skills`, then `claude plugin install typesafe@typesafe-ai`. If you're in another agent, run `npx skills add typesafe-ai/skills --skill typesafe-ai` and select your agent. Use one installation method. You can read the skill directly at https://github.com/typesafe-ai/skills/blob/main/skills/typesafe-ai/SKILL.md (raw: https://raw.githubusercontent.com/typesafe-ai/skills/main/skills/typesafe-ai/SKILL.md). Then use the TypeSafe skill when working on this project.
    ```
  </Tab>
</Tabs>

2. **告诉你的编码 agent** 在构建过程中使用 TypeSafe 技能：

```plaintext title="Coding agent prompt" theme={null}
Let's build a simple CLI that uses Jev to evaluate a set of supplied texts on multiple dimensions. Use the TypeSafe skill to understand how to use the TypeSafe API and how to structure the system. Ask me questions about what kinds of texts I want to evaluate and on what dimensions.
```

<Note>
  建议生成并将 TypeSafe API 密钥保存在环境变量中（例如 `TYPESAFE_API_KEY`）。如果你在本教程中运行 Notebook，也可参考第零章配置 `.env` 与多环境隔离。
</Note>

更多示例提示词及常见问题（如 agent 未触发技能）请参见 [Agent 技能](/agent-skill) 页面。

## 编写代码：发起第一个请求

以下展示如何在常用语言中调用 Jev。Python、JavaScript 和 TypeScript 示例使用官方 SDK；Bash 示例直接调用 HTTP API。

先创建工作目录并设置 API 密钥（Bash 适用于 macOS、Linux 或 Windows WSL）：

```bash theme={null}
mkdir typesafe-quickstart
cd typesafe-quickstart
export TYPESAFE_API_KEY="your-api-key"
```

下面的示例发送一条客服工单，并在一次请求中同时向 Jev 提出三个问题：应由哪个团队处理、客户的沮丧程度，以及是否紧急。

<Tabs>
  <Tab title="Python">
    需要 Python 3.10 或更高版本。使用 `pip` 或 `uv` 安装 SDK：

    ```bash title="pip" theme={null}
    python3 -m venv .venv
    .venv/bin/pip install typesafe-sdk
    ```

    ```bash title="uv" theme={null}
    uv init --bare
    uv add typesafe-sdk
    ```

    保存为 `route_ticket.py`：

    ```python theme={null}
    from typesafe_sdk import Choice, Noul, Score, TypeSafeClient

    ticket = "Our API integration started returning 500 errors on every request about 20 minutes ago, and we can't process any customer orders until this is fixed."

    with TypeSafeClient(model="jev-latest") as client:  # 自动读取 TYPESAFE_API_KEY
        response = client.system_one(
            state=ticket,
            questions={
                "department": Choice(
                    instructions="Which team should handle this",
                    criteria={
                        "billing": "Payment or subscription issues",
                        "technical": "Bugs or integration problems",
                        "sales": "Pricing or account questions",
                    },
                ),
                "frustration": Score(
                    instructions="How frustrated the customer appears",
                    criteria=[
                        "Calm, just stating facts",
                        "Frustrated but civil",
                        "Very angry, strong language",
                    ],
                ),
                "is_urgent": Noul(
                    instructions="The message conveys urgency or time-sensitivity",
                ),
            },
        )

    print(response.choices["department"].choice)
    print(response.scores["frustration"].score)
    print(response.nouls["is_urgent"].noul)
    ```

    运行：

    ```bash theme={null}
    .venv/bin/python route_ticket.py
    ```
  </Tab>

  <Tab title="JavaScript / TypeScript">
    JavaScript 需要 Node.js 22+；直接运行 TypeScript 需要 Node.js 22.18+。安装 SDK 并设为 ES 模块：

    ```bash theme={null}
    npm install @typesafe-ai/sdk
    npm pkg set type=module
    ```

    保存为 `route_ticket.ts`（或 `.js`）：

    ```typescript theme={null}
    import { choice, noul, score, TypeSafeClient } from "@typesafe-ai/sdk";

    const ticket = "Our API integration started returning 500 errors on every request about 20 minutes ago, and we can't process any customer orders until this is fixed.";

    const client = new TypeSafeClient({ defaultModel: "jev-latest" }); // 自动读取 TYPESAFE_API_KEY
    const response = await client.systemOne({
      state: ticket,
      questions: {
        department: choice("Which team should handle this", {
          billing: "Payment or subscription issues",
          technical: "Bugs or integration problems",
          sales: "Pricing or account questions",
        }),
        frustration: score("How frustrated the customer appears", [
          "Calm, just stating facts",
          "Frustrated but civil",
          "Very angry, strong language",
        ]),
        is_urgent: noul("The message conveys urgency or time-sensitivity"),
      },
    });

    console.log(response.answers.department.choice);
    console.log(response.answers.frustration.score);
    console.log(response.answers.is_urgent.noul);
    ```

    运行：

    ```bash theme={null}
    node route_ticket.ts
    ```

    TypeScript 会根据你的问题自动推断答案类型，例如 `response.answers.department.choice` 的类型为 `"billing" | "technical" | "sales"`。
  </Tab>

  <Tab title="Bash (cURL)">
    需要 curl 7.76 或更高版本。保存为 `route_ticket.sh`：

    ```bash theme={null}
    #!/usr/bin/env bash
    set -euo pipefail
    : "${TYPESAFE_API_KEY:?Set TYPESAFE_API_KEY first.}"

    curl --fail-with-body --silent --show-error \
      https://api.typesafe.ai/v1/systemone \
      -H "Authorization: Bearer $TYPESAFE_API_KEY" \
      -H "Content-Type: application/json" \
      --data-binary @- <<'JSON'
    {
      "state": "Our API integration started returning 500 errors on every request about 20 minutes ago, and we can't process any customer orders until this is fixed.",
      "model": "jev-latest",
      "questions": {
        "department": {
          "type": "choice",
          "instructions": "Which team should handle this",
          "criteria": {
            "billing": "Payment or subscription issues",
            "technical": "Bugs or integration problems",
            "sales": "Pricing or account questions"
          }
        },
        "frustration": {
          "type": "score",
          "instructions": "How frustrated the customer appears",
          "criteria": [
            "Calm, just stating facts",
            "Frustrated but civil",
            "Very angry, strong language"
          ]
        },
        "is_urgent": {
          "type": "noul",
          "instructions": "The message conveys urgency or time-sensitivity"
        }
      }
    }
    JSON
    ```

    运行：

    ```bash theme={null}
    bash route_ticket.sh
    ```
  </Tab>
</Tabs>

Jev 会针对同一状态并行评估每个问题，并按你提供的 ID 返回结果：`choice` 是团队标签，`score` 是三级沮丧量规上的位置（0–2），`noul` 是紧迫性的概率（0–1）。

Python、JavaScript 和 TypeScript 示例会打印这三个值：

```text title="示例输出" theme={null}
technical
0.59
0.99
```

Bash 示例会输出单行原始 JSON。不同 Jev 版本的具体概率与置信度数值可能有所差异，固定阈值场景建议显式指定带版本 ID（如 `jev-1.16.0`），详见[模型](/models#固定模型版本)。

## 调用 HTTP API

上述语言示例均调用同一个端点：

```http theme={null}
POST https://api.typesafe.ai/v1/systemone
Authorization: Bearer <API_KEY>
Content-Type: application/json
```

<Accordion title="查看格式化原始响应示例（jev-1.16.0）">
  ```json theme={null}
  {
    "model": "jev-1.16.0",
    "answers": {
      "department": {
        "type": "choice",
        "choice": "technical",
        "confidence": 1.0,
        "probabilities": {
          "billing": 0.0,
          "technical": 1.0,
          "sales": 0.0
        }
      },
      "frustration": {
        "type": "score",
        "score": 0.59,
        "confidence": 0.38,
        "legend": {
          "0": "Calm, just stating facts",
          "1": "Frustrated but civil",
          "2": "Very angry, strong language"
        },
        "probabilities": {
          "0": 0.41,
          "1": 0.59,
          "2": 0.0
        }
      },
      "is_urgent": {
        "type": "noul",
        "noul": 0.99
      }
    },
    "usage": {
      "input_tokens": 428,
      "output_tokens": 73
    }
  }
  ```

  注：上述数值结构来自官方快速开始示例（原响应基于 `jev-1.14.0`），生产场景请以实际返回的 `model` 字段与概率为准。
</Accordion>

完整的请求字段、问题类型与答案类型请参见 [API 参考](/api)；安装、重试策略和类型化用法请参见[客户端 SDK](/sdk)。

## 在线试用：Playground

无需写代码，直接在浏览器里试用 Jev：

1. **打开 [Playground](https://console.typesafe.ai/playground)** 并登录。
2. **粘贴任意文本**作为状态。

```plaintext title="Sample state" theme={null}
Our API integration started returning 500 errors on every request about 20 minutes ago, and we can't process any customer orders until this is fixed.
```

3. **添加一个问题。**试试 Noul 问题：`"Does this message express urgency?"`

```json theme={null}
{
  "urgency": {
    "type": "noul",
    "instructions": "Does this message express urgency?"
  }
}
```

4. **添加更多问题。**在一次调用中混用 Noul、Choice 和 Score，并一次查看所有结果。

## 后续步骤

即使你已经很熟悉 LLM，把原语组合成更大的可靠系统仍需要练习。[AI 入门](/introduction/machine-learning-primer)解释了为什么 Jev 返回校准概率而不是生成文本，以及这如何改变你的构建方式。

建议继续阅读 [原语（问题）](/primitives)、[应用场景地图](/concepts/use-case-map)、[错误与重试](/sdk/python/usage) 和 [并行问题实战指南](/cookbooks/parallel_questions)。
