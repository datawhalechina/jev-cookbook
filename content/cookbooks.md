# 实战指南

> 端到端的实战示例，展示 TypeSafe 如何在真实问题中发挥作用，从几个问题到完整流水线。

每个实战指南都是一个完整的示例：一个真实数据集、围绕它作出决策的 System One 问题，以及把这些决策变成可用系统的代码。当你想看[原语](/primitives)与[模式](/patterns)如何在一个具体问题上组合起来时，可以读其中一篇，也可以直接复制作为起点。

本节假设你已了解 [TypeSafe 原语](/primitives)，并理解[置信度的工作原理](/confidence)。如果还没有，请先阅读这两部分。

下方按官方最新 **6 大分类**组织：已翻译的 **18 篇**直接指向本站页面；官方后续新增的 **10 篇**（含图像与 Box 处理）标注为 `（英文原版）`，直达官方页面。

## LLMs 与智能体

把 Jev 与 LLM 或智能体结合：挑选工具和技能、筛查输入输出、核验生成结果。

| 实战指南 | 它做什么 | 语言 | 难度 |
| - | - | - | - |
| [函数调用](/cookbooks/function_calling) | 把自然语言交易请求映射到普通类型化函数调用（置信度感知的闭合集合参数）。 | Python | 进阶 |
| [技能建议](/cookbooks/skill_suggestion) | 从 Nous Research Hermes 目录的 194 个技能中，用两次请求排序并复查最佳候选。 | Python | 进阶 |
| [面向 LLM 的防护栏](/cookbooks/llm_guardrails) | 用一次请求筛查进出 LLM 应用的每条消息，按自定义阈值放行、复核、拦截或转客服。 | Python | 进阶 |
| [复核引用](/cookbooks/citation_check) | 对照原始文档发现错误或虚构的引用；同时提供官方 [TypeScript 版（英文原版）](https://docs.typesafe.ai/cookbooks/citation_check/typescript)。 | Python | 入门 |
| [对照原文核验 LLM 回答（英文原版）](https://docs.typesafe.ai/cookbooks/verify_llm_outputs) | 用一次请求中的三个 Noul 判断 LLM 回答是否由给定段落推出，将存疑回答送交复核。 | Python | 入门 |
| [对 RAG 段落分类](/cookbooks/classifying_rag_passages) | 用一次请求为检索段落打分，再由代码决定哪些段落送入回答模型。 | Python | 进阶 |
| [简单记忆系统（英文原版）](https://docs.typesafe.ai/cookbooks/basic_memory) | 让 Jev 判断哪些请求和回答值得记住，并在后续调用中自动注入记忆。 | Python | 入门 |

## 分类

把输入归入任意深度的类别。

| 实战指南 | 它做什么 | 语言 | 难度 |
| - | - | - | - |
| [层次化分类](/cookbooks/hierarchical_classification) | 基于 Choice 概率的并行束搜索，在专利、商品、生物医学与代码层级中分类。 | Python | 进阶 |
| [基于置信度的分类](/cookbooks/classification_using_confidence) | 把 SEC 年报分到 75 个行业组，根据置信度决定上报细分行业还是上级大类。 | Python | 入门 |
| [Twitch 聊天过滤器（英文原版）](https://docs.typesafe.ai/cookbooks/twitch_chat_filter) | 对每条聊天并发发 3 个问题：隐藏辱骂/垃圾/未经请求的剧透提示，模糊剧透并高亮提问。 | Python | 入门 |

## 抽取

从杂乱的文本中提取类型化值与结构。

| 实战指南 | 它做什么 | 语言 | 难度 |
| - | - | - | - |
| [SDE 级联](/cookbooks/sde_cascade) | 用廉价模型抽取结构化数据，Jev 逐字段核验，仅在触发异常时升级到推理模型。 | Python | 进阶 |
| [日期抽取](/cookbooks/date_extraction_cookbook) | 向 Jev 询问文本提到的日期组成部分，在代码中解析、校验并用置信度门控复核。 | Python | 入门 |
| [预解析值抽取](/cookbooks/pre_parsed_value_extraction_cookbook) | 先用正则找出邮箱、电话与金额候选，再让 Jev 挑选请求所指项并由代码规范化。 | Python | 入门 |
| [结构恢复](/cookbooks/autoformat) | 两次请求从丢失格式的纯文本重建 Markdown：先拼接硬换行，再对区块分类。 | Python | 入门 |
| [购物车结构化（英文原版）](https://docs.typesafe.ai/cookbooks/cart_from_primitives) | 用「收缩选项」Choice 循环把自然语言点单拆成购物车条目，再批量补全每个条目的字段。 | Python | 入门 |

## 搜索与匹配

找出与查询或彼此匹配的行、段落或记录。

| 实战指南 | 它做什么 | 语言 | 难度 |
| - | - | - | - |
| [重排序](/cookbooks/rerank_typesafe) | 对 40 个 CLERC 法律查询的 30 段落 BM25 短名单重排（官方最新数字：top-1 从 5% 升至 30%，top-10 从 38% 升至 65%）。 | Python | 入门 |
| [无限基数选择（英文原版）](https://docs.typesafe.ai/cookbooks/infinite_cardinality_choice) | 从 5,000 部电影中找出模糊描述的那部：短简介 Noul 初筛 → Top 80 长简介复筛 → Top 20 Choice（首位命中 78%，向量短名单 33%）。 | Python | 进阶 |
| [逐行搜索](/cookbooks/semantic_find) | 为 GitHub 服务条款构建语义搜索：Choice 给 218 个行 ID 打分，配套 Noul 判断是否存在答案。 | Python | 入门 |
| [网页搜索问答（英文原版）](https://docs.typesafe.ai/cookbooks/web_search_answers) | 配合任意网页搜索 API，由 Jev 决策是否搜索、读哪些结果、何时存在歧义以及何时停止。 | Python | 进阶 |
| [知识图谱实体对齐](/cookbooks/entity_alignment) | 用一个 Score 加三个伴随 Noul 对 450 个 Wikidata / MusicBrainz 专辑候选对进行对齐路由。 | Python | 入门 |
| [智能提词器（英文原版）](https://docs.typesafe.ai/cookbooks/intelliprompter) | 随演讲者实时转写自动勾选讲稿要点：对未覆盖要点打分，过阈值后保持勾选。 | Python | 入门 |

## 核心技巧

榨干每个问题的价值：重复检验、批量合并、特征工程。

| 实战指南 | 它做什么 | 语言 | 难度 |
| - | - | - | - |
| [自一致性：Choices](/cookbooks/consistency_choice_cookbook) | 重复询问同一个审核问题，衡量决策翻转频率（无需标准答案的稳定性测试）。 | Python | 入门 |
| [自一致性：Nouls](/cookbooks/consistency_noul_cookbook) | 重复询问同一个理赔问题，对比 LLM 与 Jev 在边界样本上的概率一致性。 | Python | 入门 |
| [并行问题](/cookbooks/parallel_questions) | 对 GDPR 维基文章运行 13 题监管简报（官方最新数字：合并单次调用便宜 12.2 倍、快 11.8 倍）。 | Python | 入门 |
| [自动研究特征发现](/cookbooks/autoresearch_feature_discovery) | 让 LLM 提出问题、Jev 批量回答生成数值特征，再训练并迭代改进 CatBoost 回归器。 | Python | 高级 |

## 图像处理

在照片和扫描件中定位目标，并复核 OCR 读取结果。

| 实战指南 | 它做什么 | 语言 | 难度 |
| - | - | - | - |
| [读取扫描疫苗接种记录（英文原版）](https://docs.typesafe.ai/cookbooks/reading_scanned_documents) | 用 Noul + Box 定位每项疫苗记录，用含「无法辨认」选项的 Choice 读取年份，再发纯文本请求校验有效期。 | Python | 进阶 |
| [OCR 置信度与边界框（英文原版）](https://docs.typesafe.ai/cookbooks/ocr_confidence_bounding_boxes) | 核验发票照片的 OCR 抽取字段：Jev 框出位置，分别对照整页与裁剪图打分，低分送人工复核。 | Python | 进阶 |
| [喂鸟器相机访客日志（英文原版）](https://docs.typesafe.ai/cookbooks/feeder_watch) | 每次向 Jev 发送帧图与 5 个问题（含定位鸟类的 Box），再用普通代码汇总各物种到访日志。 | Python | 进阶 |

<Tip>
  官方还新增了 LangChain、Pydantic AI、DSPy 和 n8n 的集成指南，参见[框架集成](/integrations)。
</Tip>
