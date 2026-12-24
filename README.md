<div align="center">

<img src="assets/jev-logo.jpg" alt="Jev Cookbook Logo" width="280" border-radius="16px">

# Jev Cookbook

### 面向 System One 决策模型的开源中文实战教程与多模型评测库

基于 **Jev 1.16（LTSafe）**、**Gemini Decision 2** 与 **GPT-6 Luna** 的文本与视觉决策实测｜11 章主线 + 多模态实验室 + 在线/离线双版本 Notebook + Laya 本地 RLCD 微调

[![Stars](https://img.shields.io/github/stars/datawhalechina/jev-cookbook?style=social)](https://github.com/datawhalechina/jev-cookbook/stargazers)
[![Forks](https://img.shields.io/github/forks/datawhalechina/jev-cookbook?style=social)](https://github.com/datawhalechina/jev-cookbook/network/members)
[![License](https://img.shields.io/badge/License-CC%20BY--NC--SA%204.0-lightgrey.svg)](https://creativecommons.org/licenses/by-nc-sa/4.0/deed.zh-hans)
[![Online](https://img.shields.io/badge/在线阅读-Jev%20Cookbook-blue)](https://datawhalechina.github.io/jev-cookbook/)

</div>

## 🔥 最新动态（News）

- **2026-12-25 · Jev 1.16 + Gemini Decision 2 + GPT-6 Luna 多模型与视觉验证全面落地**
  - 完成 **Jev 1.16（首个 LTSafe）**、**Gemini Decision 2** 与 **GPT-6 Luna（GPT Decisions API）** 的同题实测对照，覆盖 **231 题文本决策** 与 **497 题视觉多模态决策**（含 V1–V6 图像理解、单据图文与 Computer Use 定位）。
  - 补跑通过 **`jev-1.16.0` 原生多模态实时验收**：`GET /v1/models`、中文工单文本多问、工位图进度 Choice/Noul 与同图三目标原生 Box 全部 **HTTP 200**，3/3 参考框中心命中（IoU `0.694–0.892`），脱敏记录见 [`jev_live_smoke_20261225.json`](main/MM_多模态决策实验室/data/jev_live_smoke_20261225.json)。
  - 上线 **[第零章开始之前](main/00_开始之前/README.md)**（含 `.env` 配置、`.env.example` 模板与 `uv / venv / conda` 多环境隔离防翻车指南）及 **[MM 多模态决策实验室](main/MM_多模态决策实验室/README.md)**（`M1_看图`、`M2_文字与单据`、`M2b_ComputerUse`、`M5_综合验收`）。
  - 第 1–2 章、第 6 章与中文参考文档同步至 **Jev 1.16**（新增版本迁移案例 A/B/C、`run_meta.json` 断点续跑指纹校验、促销价与美国区域端点计价解析）；修复第 5 章 `LocalSimulator` 中文全屋灯与状态查询 Bug（#13）及静态站内嵌教程链接。全量 **113 项测试 / 358 子用例**通过。
- **2026-12-17 · 在线默认版与离线模拟版分离**
  - 前五章 Notebook 全面拆分为**默认精简在线版**（`main/01..05/`，移除替身脚手架、保留真实输出）与**独立离线模拟版**（[`main/offline/`](main/offline/README.md)，28 本，零密钥跑通全部分支）。
- **2026-10 · 十一章主线教程与知识库发布**
  - 发布 11 章中文教程、18 篇官方 Cookbook 复刻、语音 3D 智能家居、231 题评测框架、Pi/DSH Agent 集成与 Laya 本地 RLCD 微调全流程。

## 🧪 多模型与多模态验证一览

### 文本决策 231 题四模型对照（2026-12-17，原生 Choice 口径）

| 模型 | 正确 / 231 | 准确率 | 中位延迟 P50 | 尾部延迟 P95 | 备注 |
|---|---:|---:|---:|---:|---|
| **Gemini Decision 2** | **219 / 231** | **94.81%** | 388 ms | 981 ms | 本轮答对最多 |
| **Jev 1.16** | 218 / 231 | 94.37% | 345 ms | 718 ms | 首个 LTSafe（支持至 2028-12-16） |
| **GPT-6 Luna** | 206 / 231 | 89.18% | 856 ms | 1,803 ms | OpenAI Decisions API |
| **Jev 1.14** | 205 / 231 | 88.74% | **281 ms** | **341 ms** | 中位与尾部延迟最低 |

> 注：以上为同批 231 道公开题的单轮实测对照，各服务网络路径与并发不同，延迟仅供本次运行参考；按第六章统一评分器并列规则，`GPT-6 Luna` 为 `205/231（88.74%）`。第六章基线归档仍单独保留 `2026-12-13` 的 `jev-1.14.0` 运行，不与新版本混记。

### 视觉多模态决策对照（[多模态决策实验室](main/MM_多模态决策实验室/README.md)）

- **497 题视觉 Choice**（477 道有参考答案 + 20 道主观偏好单列，覆盖 **V1** 目标与空间、**V2** 可见线索、**V3** 作业验收与设备状态、**V4** 文字与结构化图文、**V5** 画质与风格、**V6** Computer Use 九宫格与候选点击）：
  - `Gemini Decision 2`：**`445 / 477`**（V6 候选点击 `60/60`）
  - `Jev 1.16`：**`443 / 477`**（V6 候选点击 `60/60`）
  - `GPT-6 Luna`：**`416 / 477`**（V6 候选点击 `57/60`）
- **Jev 1.16 原生 Box 自由框定位**：
  - 2026-12-17 历史 60 题自由框：中心命中 **`51 / 60`**，`IoU ≥ 0.5` 为 **`23 / 60`**（OpenAI 与 Google 自由框未测）。
  - 2026-12-25 原创工位图（`workstation.png`，`640×300`）实时验收：3 个已知参考框 **3/3 中心命中**（`progress_bar` IoU `0.759`、`lamp` `0.694`、`laptop` `0.892`），详细记录见 [`jev_live_smoke_20261225.json`](main/MM_多模态决策实验室/data/jev_live_smoke_20261225.json)。

## 🎯 项目介绍

大模型应用里最常见也最脆弱的一环，是把模型生成的文本**解析**回程序能用的决策——慢、贵、还会坏。System One 模型代表另一条路线：**原生输出类型化决策与校准概率**，分支、排序、路由直接交给代码。

本项目提供 **11 章可运行中文教程 + 多模态决策实验室 + 全站中文参考文档 + 260 份知识库 Markdown**：从 `Choice` / `Score` / `Noul` / `Box` 原语起步，一路打通 **Jev 1.16 / Gemini Decision 2 / GPT-6 Luna** 多模型评测、语音 3D 智能家居、Agent 工具门控，以及用 RLCD 微调开源同类模型（Laya）。

## 📚 快速开始

- **在线阅读**：[课程首页](https://datawhalechina.github.io/jev-cookbook/)（课程介绍、十一章导读、多模态实验室与学习路线）
- **准备与选修**：[第零章开始之前](main/00_开始之前/README.md) · [MM 多模态决策实验室](main/MM_多模态决策实验室/README.md)
- **拓展阅读**：[全部知识库](https://datawhalechina.github.io/jev-cookbook/materials/)（社区工程、研究文章、评测与训练资料，支持站内搜索）
- **动手学习**：克隆仓库，进入 [`main/`](main/README.md) 配置环境（`./setup_env.sh`）并运行各章 Notebook。

**✨ 你将收获什么？**

- **在线 / 离线双版本，零门槛实验**：前五章正式目录默认精简在线版（直连真实 API）；无密钥或网络受限时可直接使用 [`main/offline/`](main/offline/README.md) 下 28 本离线模拟版，多模态实验室 4 本同样支持零费用本地运行
- **四类原语与原子提问纪律**：掌握 `Choice` / `Score` / `Noul` 及图像扩展 `Box` 的设计方法——一题只问一件事，组合与控制权交给代码
- **多模型与多模态实测视野**：对比 `Jev 1.16`、`Gemini Decision 2` 与 `GPT-6 Luna` 在 231 题文本决策和 497 题视觉任务上的准确率、延迟、成本与边界
- **真实数据与可复核归档**：概率、延迟、token 与 Box 几何坐标均来自可追溯实测记录，人工教学示例明确标注
- **18 篇官方实战配方**：重排序、语义搜索、结构恢复、函数调用、引用核查、防护栏、预解析值抽取……每篇独立可跑并附工程踩坑
- **完整应用与 Agent 集成**：语音驱动 3D 智能家居（投机提示 + 串并行编排）、12 个应用项目，以及 Pi / DSH Agent 判断门控
- **评测方法论与本地微调**：无重试/无回退/预算记账/配置指纹校验的评测管线，以及 Laya 从数据构造、RLCD 微调到本地服务的全流程

## 📖 内容导航

| 章节 | 关键内容 | 状态 |
|---|---|---|
| **第一部分：入门与核心** | | |
| [第零章 开始之前](main/00_开始之前/README.md) | 学习路线、`.env` 密钥配置、多环境隔离（uv / venv / conda）与 API 用量说明 | ✅ |
| [第一章 认识 Jev](main/01_认识Jev/README.md) | Jev 1.16 与 LLM 区别、三原语一次调用、LTSafe 生命周期、校准与赛事指挥台实验 | ✅ |
| [第二章 核心概念](main/02_核心概念/README.md)（5 册核心 + 2 册选修） | System One、State（含 36k/32k/262k 案例 C）、原语、置信度（含 1.14→1.16 案例 A）、应用构建；选修：图像输入与 Box 定位（Jev 1.14 / 1.16 案例 B） | ✅ |
| [第三章 架构模式](main/03_架构模式/README.md) | 推测性扇出、置信度门控、复合评分、意图路由 | ✅ |
| **第二部分：实战与实验** | | |
| [第四章 实战指南](main/04_实战指南/README.md)（18 册） | 官方 Cookbook 逐篇复刻，篇尾「知识补充」 | ✅ |
| [第五章 智能家居实验](main/05_智能家居实验/README.md) | 投机提示实测 + 内嵌 3D 沙盒（中文全屋灯与状态查询模拟器） | ✅ |
| [MM 多模态决策实验室](main/MM_多模态决策实验室/README.md) | `M1_看图`、`M2_文字与单据`、`M2b_ComputerUse`、`M5_综合验收`；三家视觉历史对照与 `jev-1.16.0` 实时补跑记录 | ✅ 视觉选修 |
| [第六章 模型评测](main/06_模型评测/README.md) | 231 题基准、续跑指纹校验、`jev-1.16` 分期/区域计价解析、Jev vs Laya 与版本迁移说明 | ✅ |
| **第三部分：研究与生态** | | |
| [第七章 实战应用](main/07_实战应用/README.md) | 12 个可运行项目：游戏、闭环控制、网页智能体与应用工作流 | ✅ |
| [第八章 前沿研究](main/08_前沿研究/README.md) | Jev-Mem（记忆）与 JevHarness（控制流）研究快照 | ✅ |
| [第九章 Agent 集成](main/09_Agent集成/README.md) | Pi 工具调用 gate 判断 + DSH 决策协作复盘 | ✅ |
| [第十章 本地模型](main/10_本地模型/README.md) | Laya 全流程：介绍对比、RLCD 微调、中文数据集、本地服务 | ✅ |
| [第十一章 知识库](main/11_知识库/README.md) | 官方文档中译、社区项目快照、独立评测与训练文章 | ✅ |

### 配套资源

- **TypeSafe 中文参考文档**：[文档入口](https://datawhalechina.github.io/jev-cookbook/introduction/)（非官方社区翻译，已同步 `jev-1.16.0` LTSafe / `Box confidence` / `262k` 长上下文头，以[英文原版](https://docs.typesafe.ai)为准）
- **离线模拟目录**：[`main/offline/`](main/offline/README.md)（第一至五章 28 本零密钥模拟 Notebook）

## 🗺️ 开发计划与工程生态

### 近期已完成

- [x] **第零章入门防翻车指南**：上线 [`main/00_开始之前/`](main/00_开始之前/README.md) 与 [`.env.example`](main/00_开始之前/.env.example)，覆盖 `uv / venv / conda` 多环境隔离、`.env` 加载与连通性自检
- [x] **在线 / 离线双版本分离**：第 1–5 章默认保留精简在线版，[`main/offline/`](main/offline/README.md) 收录 28 本零密钥离线模拟版并加固输入键匹配
- [x] **Jev 1.16（LTSafe）升级同步**：更新中文参考页（`Box confidence`、`262k` 长上下文头、LTSafe 至 2028-12-16、促销与区域端点计价）及第 1 / 2 / 6 章迁移案例 A / B / C
- [x] **多模型与多模态验证**：完成 **Jev 1.16**、**Gemini Decision 2** 与 **GPT-6 Luna** 的 231 题文本与 497 题视觉对照，补跑通过 `jev-1.16.0` 原生多模态实时验收并上线 [MM 多模态决策实验室](main/MM_多模态决策实验室/README.md)
- [x] **核心缺陷清零与回归验证**：修复第 5 章 `LocalSimulator` 中文全屋灯与状态查询（#13）、第 6 章 `run_meta.json` 续跑指纹校验、静态站内嵌教程链接重写，`pytest main/tests/` **113 项 / 358 子用例**全绿

### 后续开发计划

#### 1. Jev 工程专用配套库与统一接口
- [ ] **Jev 工程专用配套库**：沉淀面向业务落地的 Jev 工程专用库（决策编排、置信度门控路由、预算与审计记录、离线回放），方便直接联动 Jev 使用，并在教程中同步补充完整用法与实战示例
- [ ] **统一决策接口 `decision_lab`**：冻结安装方式、运行模式（live / replay）与输入标识，完成 Jev / OpenAI / Google 三家适配器实现与联调

#### 2. 跨模型对比与评测升级
- [ ] **新增专题课**：补充跨模型决策对比课（同一工单的多接口对照）与 `模型 models` 专题 Notebook
- [ ] **第六章评测框架扩展**：新增原生 Gemini / OpenAI 决策适配器并整合四模型 231 题归档
- [ ] **工程瘦身与可视化**：合并双份 `llm_eval` 维护副本，并将第 6 章 5 张评测 SVG 图表中文化

#### 3. 多模态决策实验室扩展
- [ ] **原生 PDF 对比**：补充 2 页 PDF 向量勾选框 vs 纯文本提取实验
- [ ] **`M3` 短音频对比课**：ASR 转写文本 vs 原生听音判断语气与停顿
- [ ] **`M4` 短视频对比课**：录屏抽帧 vs 原生看视频
- [ ] **`M5` 完整 12 工单跨模态验收**：串联图文 / PDF / 音频 / 视频混合工单与多模型实测，接入统一在线接口后明确在线 / 离线分层

#### 4. 基础章节精修与知识库反哺
- [ ] **知识库研究反哺前六章**：引入阈值调优与 Platt 校准、Choice 选项顺序敏感性、能力边界消融等高质量研究结论
- [ ] **视觉与体验优化**：补充 Jev 1.16 发布升级知识库文档、为第 1–4 章补齐官方架构配图、本地化第 5 章 3D 沙盒前端资源并持续优化可读性

#### 5. 社区工程实践持续汇总
- [ ] **长期维护**：持续将我们在真实项目与社区中遇到的优质 Jev 工程实践、架构模式与复盘收录到本项目与[第十一章知识库](main/11_知识库/README.md)

欢迎点一个 **Star / Watch** 持续关注项目更新；如果你也在生产或实验中使用了 Jev，欢迎通过 [Issue / PR](https://github.com/datawhalechina/jev-cookbook/issues) 一起交流共建。

## 💡 如何学习

**目标人群**：具备基础 Python 能力、想把类型化判断接入软件与 Agent 的开发者、工程师与学生；不需要机器学习背景。

**前置要求**：Python ≥ 3.10、会用 Jupyter Notebook；`TYPESAFE_API_KEY`（[控制台获取](https://console.typesafe.ai/keys)，**可选**——无密钥可使用 [`main/offline/`](main/offline/README.md) 或多模态实验室离线练习）。

**学习路径**：

- **第一次接触**：先看 [第零章开始之前](main/00_开始之前/README.md)，再走通第 `1 → 2 → 3` 章建立完整图景；
- **想动手做应用**：第 4 章按需挑配方跑，第 5 章体验语音/文字指挥 3D 房间，第 7 章拆解真实应用边界；
- **想比较模型或做多模态**：从 [MM 多模态决策实验室](main/MM_多模态决策实验室/README.md) 进入 [第六章模型评测](main/06_模型评测/README.md)，再探索第 10 章 Laya 本地微调；
- **想接入自己的 Agent**：聚焦置信度门控与第 9 章 Pi / DSH 集成。

各章运行细节见 [`main/README.md`](main/README.md)，维护与验证规范见 [main/MAINTENANCE.md](main/MAINTENANCE.md) 和 [AGENT.md](AGENT.md)。

## 🤝 贡献与反馈

- 🐛 **报告 Bug**：[提交 Issue](https://github.com/datawhalechina/jev-cookbook/issues) 描述问题与复现步骤
- 💬 **提出建议**：新章节方向、实验选题、翻译勘误，欢迎开 Discussion / Issue 讨论
- ✍️ **完善内容**：欢迎 PR 投稿你的 Jev 实验（参考第 6 章与多模态实验室范例），工作流见 [AGENT.md](AGENT.md)
- 🌟 **分享实践**：把你用 Jev 做出的应用投稿到第 7 章应用合集

## 🙏 致谢

| 成员 | GitHub | 负责内容 |
|---|---|---|
| 王熠明 | [Bald0Wang](https://github.com/Bald0Wang) | 项目负责人 · 基础教程 · laya部署及微调 · 部分应用实现 |
| 征达 | [lzdFeiFei](https://github.com/lzdFeiFei) | 教程作者 · 基础教程 · 部分应用实现 · pi jev应用 |
| 辅元 | [Fyuan0206](https://github.com/Fyuan0206) | 教程作者 · 基础教程 · 部分应用实现 · jev harness |
| 博辰 | [Micheal024](https://github.com/Micheal024) | 教程作者 · 基础教程 · 模型测评 · 多模态决策实验室 |
| 荞麦 | [yeyeyeyeeeee](https://github.com/yeyeyeyeeeee) | 教程作者 · 基础教程 · jev dsh插件 |

**特别感谢** [TypeSafe AI](https://typesafe.ai) 提供优秀的官方文档与 Playground；感谢 [NanoJev](https://github.com/TianyuCodings/NanoJev)、[JevBench](https://github.com/fstandhartinger/jevbench)、[Jev-Mem](https://github.com/libingzheren/Jev-Mem) 等上游开源项目。

## ⭐ Star History

[![Star History Chart](https://api.star-history.com/svg?repos=datawhalechina/jev-cookbook&type=Date)](https://star-history.com/#datawhalechina/jev-cookbook&Date)

如果这个项目对你有帮助，欢迎点一个 Star ✨

## 📢 关注我们

<div align="left">
<a href="https://github.com/datawhalechina">
<img src="https://img.shields.io/badge/Datawhale-开源组织-blue" alt="Datawhale">
</a>
</div>

**Datawhale** 是一个专注于数据科学与 AI 领域的开源组织，汇集了众多领域院校和知名企业的优秀学习者，聚合了一群有开源精神和探索精神的团队成员。本项目将以 Datawhale 开源课程标准持续维护，欢迎加入一起学习成长。

## 🎓 引用

如果你在研究或项目中使用了本教程，欢迎引用：

```bibtex
@misc{jev_cookbook2026,
  title        = {Jev Cookbook: Jev 中文教程与知识库},
  author       = {Bald0Wang and Micheal024 and lzdFeiFei},
  year         = {2026},
  url          = {https://github.com/datawhalechina/jev-cookbook},
  note         = {TypeSafe System One 模型的中文开源教程与多模型评测库}
}
```

## 📜 开源协议

<a rel="license" href="https://creativecommons.org/licenses/by-nc-sa/4.0/deed.zh-hans">
<img alt="知识共享许可协议" src="https://img.shields.io/badge/CC-BY--NC--SA%204.0-lightgrey" />
</a>

本仓库原创内容采用 [署名-非商业性使用-相同方式共享 4.0 国际许可协议](https://creativecommons.org/licenses/by-nc-sa/4.0/deed.zh-hans)；收录的第三方项目（jev-games、JevBench 题集、知识库快照等）版权归各自作者，按其原许可使用。
