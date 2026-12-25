# 概率阈值路由

> 为风险更高的动作设置更高的概率阈值：答案决定「做什么」，概率决定「做不做」。

每个 Jev 答案都附带[概率分布](/confidence)。对于代码能执行的每个动作，单独决定需要多高的概率才触发。低风险动作阈值可以较低，高风险动作设置更高门槛；低于阈值的答案不应默许为「是」，而要走澄清或人工复核分支。

```mermaid actions={true} theme={null}
flowchart LR
    cmd["语音银行指令"] --> intent["Choice：intent"]
    intent --> check{"概率足够高？"}
    check -- "< 0.7 或 other" --> human["转人工客服"]
    check -- "check_balance ≥ 0.7" --> balance["展示余额"]
    check -- "approve_transfer 0.7–0.9" --> confirm["向用户澄清确认"]
    check -- "approve_transfer > 0.9" --> approve["展示转账详情并要求确认"]
```

## 示例：语音银行指令路由

对一条指令发送一个 `Choice` 问题：

```json theme={null}
{
  "model": "jev-1.16.0",
  "answers": {
    "intent": {
      "type": "choice",
      "choice": "check_balance",
      "confidence": 1.0,
      "probabilities": {
        "check_balance": 1.0,
        "approve_transfer": 0.0,
        "other": 0.0
      }
    }
  },
  "usage": { "input_tokens": 343, "output_tokens": 41 }
}
```

### 按动作风险配置不同阈值

直接读取所选选项的概率 `probabilities[choice]`：

```python theme={null}
action = response.answers["intent"]
likelihood = action.probabilities[action.choice]

if likelihood < 0.7:
    route_to_support_agent(account_id)
elif action.choice == "check_balance":
    # 低风险：0.7 即可直接展示
    show_balance(account_id)
elif action.choice == "approve_transfer":
    if likelihood > 0.9:
        # 识别意图仅用于打开确认页，不会直接划账
        show_transfer_for_confirmation(account_id)
    else:
        ask_user_to_clarify("您是否想查看待确认的转账？")
else:
    route_to_support_agent(account_id)
```

注意：**阈值只用来选择进入哪条工作流，不直接替用户划账。** 即使模型对 `approve_transfer` 给出 `0.99` 的意图概率（例如用户含糊地说 `"嗯，那个转账……好吧行"`），那也只说明用户想操作转账，并不说明用户核对过收款人和金额——真正扣款前必须保留显式确认步骤。

<Note>
  **为什么用 `probabilities[choice]` 而不是 `confidence`？** 对于选项数量固定的 Choice 问题，`confidence` 是由概率分布推导出来的，设阈值与直接看最高概率等价，而概率本身更容易按业务风险直觉理解。`confidence` 更适合用于 Score 问题（参见[置信度门控路由](/patterns/confidence-routing)）。
</Note>

## 相关指南

* [面向 LLM 的防护栏](/cookbooks/llm_guardrails)：对每类风险的概率设置复核与拦截阈值。
* [对 RAG 段落分类](/cookbooks/classifying_rag_passages)：按 Noul 概率阈值决定段落是否进入生成模型。
* [旧版：意图路由（归档）](/patterns/intent-routing)：保留作第 3 章对照。
