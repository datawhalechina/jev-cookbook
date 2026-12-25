# 框架集成（Integrations）

> 在你熟悉的智能体与工作流框架中直接使用 Jev。

每项官方集成都提供一篇「快速开始」（完成一次 Jev 请求）与一篇实战示例（构建完整应用）。以下链接均指向官方英文指南。

## LangChain

[LangChain](https://docs.langchain.com/oss/python/langchain/overview) 提供 `TypeSafeClassifier`，让普通代码或中间件向 Jev 提出 [Noul、Choice 或 Score](/primitives) 问题。

| 指南（英文原版） | 构建内容 | 所需密钥 |
| - | - | - |
| [Quickstart](https://docs.typesafe.ai/cookbooks/langchain_quickstart) | 不带 Agent，直接向 Jev 提一个问题 | TypeSafe Key |
| [Tool-call safety gate](https://docs.typesafe.ai/cookbooks/langchain_safety_gate) | 在每次工具调用前先问 Jev 把关安全性 | TypeSafe + OpenAI Key |

## Pydantic AI

[Pydantic AI](https://pydantic.dev/pydantic-ai) 将模型设为 `typesafe:jev-latest` 后，每个类型化输出字段和工具选择都会映射为 Jev 的 [Noul、Choice 或 Score](/primitives) 问题。

| 指南（英文原版） | 构建内容 | 所需密钥 |
| - | - | - |
| [Quickstart](https://docs.typesafe.ai/cookbooks/pydantic_ai_quickstart) | 直接使用 Jev 作为模型的 Agent | TypeSafe Key |
| [Banking assistant](https://docs.typesafe.ai/cookbooks/pydantic_ai_banking_assistant) | 用 Jev 路由请求、遇到歧义时向用户追问的银行助手 | TypeSafe + OpenAI Key |

## DSPy

[DSPy](https://dspy.ai) 支持将模型设为 `typesafe:jev-latest`，把 Signature 中的 `Noul`、`Choice`、`Score` 字段交给 Jev，并配合优化器在标注集上调优。

| 指南（英文原版） | 构建内容 | 所需密钥 |
| - | - | - |
| [Quickstart](https://docs.typesafe.ai/cookbooks/dspy_quickstart) | 使用 Jev 作为模型的 DSPy 程序 | TypeSafe Key |
| [Question tuning](https://docs.typesafe.ai/cookbooks/question_tuning) | 基于标注数据调优 Jev 问题的两种方法 | TypeSafe + OpenAI Key |

## n8n

[n8n](https://n8n.io/) 已上线经过验证的 [TypeSafe AI 社区节点](https://github.com/typesafe-ai/n8n-nodes-typesafe-ai)：`Evaluate` 操作把 Jev 答案附加到每条记录，`Route` 操作按单题答案把记录分流到对应出口。

| 指南（英文原版） | 构建内容 | 所需密钥 |
| - | - | - |
| [Quickstart](https://docs.typesafe.ai/cookbooks/n8n_quickstart) | 为每条消息调用 Jev 提问的工作流 | n8n + TypeSafe Key |
| [Support inbox triage](https://docs.typesafe.ai/cookbooks/n8n_support_triage) | 将客服消息分拣至五个团队的工作流 | n8n + TypeSafe Key |
