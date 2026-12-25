# Made with Jev（示例项目）

> 基于 Jev 构建的可运行项目，以及各自的工作原理。

每个页面先演示项目运行效果，再拆解背后的设计：向 Jev 提出哪些问题、如何打包成请求，以及代码如何处理返回的答案。

<CardGroup cols={2}>
  <Card title="智能家居助手" icon="home">
    [站内中文版](/demos/smart-home) · 面向类似「关掉家里所有灯」的指令，在一次调用中发送所有可能需要的问题，由代码忽略无关答案；需要拆分多动作或闲聊时再回退给 LLM。
  </Card>

  <Card title="Airbnb 房源搜索（英文原版）" icon="search">
    [docs.typesafe.ai/demos/airbnb-listing-search](https://docs.typesafe.ai/demos/airbnb-listing-search) · 在 Google Sheets 公式中用自然语言从 1,000 套开普敦房源约 1 秒挑出前 10 名：Choice 筛出 50 套、Score 排序，仅需 11 次请求而非 1,000 次。
  </Card>

  <Card title="网页搜索问答（英文原版）" icon="route">
    [docs.typesafe.ai/demos/web-search-answers](https://docs.typesafe.ai/demos/web-search-answers) · 在网页搜索 API 前置 7 个小型 Jev 决策：是否搜索、读哪些结果、去重、何时停止以及名称是否存在歧义。
  </Card>

  <Card title="文档内容审计（英文原版）" icon="clipboard-check">
    [docs.typesafe.ai/demos/content-audit](https://docs.typesafe.ai/demos/content-audit) · 在约 4 秒内对 Django 文档全部 279 页各跑 45 个问题，产出优先修复清单、速赢项与 Divio 分类，并深度扫描拼写错误。
  </Card>

  <Card title="生成式 UI（英文原版）" icon="blocks">
    [docs.typesafe.ai/demos/generative-ui](https://docs.typesafe.ai/demos/generative-ui) · 随用户输入实时展示所需表单和信息的人事门户：每次停顿发 1 次含 23 题的 Jev 请求，判断组件相关性并从候选中填入字段。
  </Card>
</CardGroup>

如果你想一步步运行代码从零构建项目，请前往[实战指南](/cookbooks)或课程[第 5 章 · 智能家居实验](/demos/smart-home)。

<Tip>
  如果你基于 Jev 构建了值得展示的项目，欢迎通过 [TypeSafe Discord](https://discord.gg/typesafe) 或本仓库 Issue 分享。
</Tip>
