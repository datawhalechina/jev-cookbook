# 先用 Noul 筛查

> 先问一个低成本的是/否问题，只有明确为「是」时才执行昂贵的后续步骤。

并非每条输入都需要走最昂贵的处理流程。先用只含输入本身的极小 `state` 问一个 Noul 问题：明确为「否」直接走轻量路径，明确为「是」才进入完整流程，落入模糊区间则单独安排复核或人工快看。

```mermaid actions={true} theme={null}
flowchart LR
    msg["新消息到达"] --> q["Noul：对方是否等待回复？"]
    q -- "< 0.3（否）" --> file["归档 / 忽略"]
    q -- "0.3 – 0.7（不确定）" --> look["人工快看"]
    q -- "> 0.7（是）" --> fetch["拉取客户记录 + 完整分拣"]
```

## 什么时候值得「先筛再跑」

Jev 在同一次请求内并行回答所有问题且只读取一次 `state`。如果后续问题复用的是**完全相同的 `state`**，不要拆分两次请求——直接用[投机式扇出](/patterns/fan-out)一次性全问完。

只有当后续步骤比第一问更昂贵时，才值得多发一次请求：

* **更大的状态**：下一步需要先查数据库、拉客户历史记录或附件。
* **更慢/更贵的模型**：下一步需要调用大语言模型（LLM）。
* **需要人工**：下一步要打扰审核员或客服。

## 示例：共享收件箱分拣

所有消息混在同一条信息流里：订单咨询、营销邮件、支付回执、感谢信和「顺便说一句」。完整分拣需要拉取客户资料并提问多个问题，因此先问一题 `expects_reply`：

```json theme={null}
{
  "model": "jev-1.16.0",
  "answers": {
    "expects_reply": {
      "type": "noul",
      "noul": 0.44
    }
  },
  "usage": { "input_tokens": 414, "output_tokens": 21 }
}
```

官方示例对五类消息的打分结果：

| 消息 | `expects_reply` |
| - | - |
| 订了升降桌两周没更新物流，30 号搬家急需回复 | `0.98` |
| 「顺便告知少了一颗螺丝，我自己有备用的已经装好了」 | `0.44` |
| 「谢谢，昨天收到桌子了，很好用」 | `0.10` |
| 「全场 8 折，退订」营销邮件 | `0.02` |
| 「付款成功，本地址不接收回复」系统回执 | `0.02` |

### 双阈值处理是、否与不确定

用 `0.7` 与 `0.3` 两个起步阈值切出三条出口，避免把模糊样本硬归为「是」或「否」：

```python title="screen.py" theme={null}
YES_ABOVE = 0.7
NO_BELOW = 0.3

def handle(message_id, screen_response):
    expects_reply = screen_response.answers["expects_reply"].noul

    if expects_reply < NO_BELOW:
        file_away(message_id)
    elif expects_reply > YES_ABOVE:
        customer = fetch_customer(message_id)
        triage(message_id, customer)
    else:
        queue_for_quick_look(message_id)
```

只有 `0.98` 那条会真正触发拉取客户档案与完整分拣请求（`request`、`urgency`、`repeat_contact`），省去大量无效查询与 token。

## 常见延伸用法

* **先校验廉价步骤的输出**：让便宜模型先跑，用 Noul 核验结果，仅把未通过的样本升级给推理模型（参见 [SDE 级联](/cookbooks/sde_cascade)）。
* **多级漏斗筛查**：例如内容管线先判「是否是中文/英文」，再判「是否和本产品有关」，逐层过滤掉无关输入。

## 相关指南

* [技能建议](/cookbooks/skill_suggestion)：先用 Noul 判断是否需要技能，再拉取全文复查。
* [智能家居助手](/demos/smart-home)：先判是否包含多个动作，只有需要时才调用 LLM 拆分。
