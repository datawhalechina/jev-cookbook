# 笔记本维护与验证

阅读入口和环境配置见 [README](README.md)，制作规范见 [项目手册](../AGENT.md)。
本页集中记录生成、检查和已保存的真实实验，避免在章节目录中重复说明。命令以 `main/` 为工作目录，
使用 README 中配置的环境；Windows 把 `.venv/bin/` 换成 `.venv\Scripts\`。

## 在线版与离线模拟版分离

第一至五章的 Notebook 均由 `generators/` 下的同一套生成器同时产出两个版本：

- **默认在线版**（位于各章正式目录 `01_认识Jev/` 至 `05_智能家居实验/`）：移除离线替身类与离线示例字典，只保留真实 API 调用与业务逻辑，减少阅读噪音；未配置 `TYPESAFE_API_KEY` 时明确提示改用离线模拟版。
- **离线模拟版**（集中放在 [`offline/`](offline/README.md) 对应子目录）：自带离线替身与内置示例（第五章回放 `archived_answers.json`），无需密钥即可跑通全部代码与分支。第六章默认读取仓库自带评测归档（`RUN_LIVE=False`），本身即可离线运行。

## 重新生成

生成器位于 `generators/`，输出路径基于脚本位置，可以从任意工作目录调用。

```bash
.venv/bin/python generators/build_foundations_notebooks.py   # 第一至三章七本全部重新生成
.venv/bin/python generators/build_primitives_notebook.py    # 只生成其中一本（每本有独立生成器）
.venv/bin/python generators/build_cookbook_notebooks.py      # 第四章 18 篇；也可以在后面加编号，如 "09 11"
```

| 生成器 | 产出 |
|---|---|
| [build_introduction_notebook.py](generators/build_introduction_notebook.py) | 第一章 认识 Jev |
| [build_system_one_notebook.py](generators/build_system_one_notebook.py) | 第二章 System One |
| [build_state_notebook.py](generators/build_state_notebook.py) | 第二章 状态 |
| [build_primitives_notebook.py](generators/build_primitives_notebook.py) | 第二章 原语 |
| [build_confidence_notebook.py](generators/build_confidence_notebook.py) | 第二章 置信度 |
| [build_build_with_typesafe_notebook.py](generators/build_build_with_typesafe_notebook.py) | 第二章 应用构建 |
| [build_patterns_notebook.py](generators/build_patterns_notebook.py) | 第三章 架构模式 |
| [build_foundations_notebooks.py](generators/build_foundations_notebooks.py) | 按阅读顺序调用上面七个生成器，执行器与测试也用它的 `CHAPTERS` |
| [build_cookbook_notebooks.py](generators/build_cookbook_notebooks.py) | `04_实战指南/` 全部 18 篇；每篇正文在 `generators/cookbooks/cNN_*.py` |
| [build_smart_home_notebook.py](generators/build_smart_home_notebook.py) | 第五章 智能家居实验 |
| [build_images_notebook.py](generators/build_images_notebook.py) | 选修·图像输入：三种证据位置、图案匹配、帧顺序与 token 对照 |
| [build_box_notebook.py](generators/build_box_notebook.py) | 选修·Box 定位：受控定位、缺失守卫、场景裁剪与扩边策略 |
| [build_pi_jev_notebook.py](generators/build_pi_jev_notebook.py) | Pi + Jev 集成 |
| [build_dsh_jev_decision_notebook.py](generators/build_dsh_jev_decision_notebook.py) | DSH 决策协作 |
| 第六章 `06_模型评测/benchmark/notebooks/_build.py` | 章首评测 Notebook 与工程版 `laya_vs_jev.ipynb`，两个入口共用同一段路径探测 |
| 第十章 `10_本地模型/` | 原 `laya/` 整目录迁入（benchmark 即第六章配套）；生成数据 `**/data_generation/generated/` 已忽略；原模型总览文档改名 `模型介绍与对比.md` |
| 第十一章 `11_知识库/` | jev-cookbook 全量快照（28MB，来源私有仓库）；更新时从 datawhalechina/jev-cookbook 重新导出 |
| 第九章 `09_Agent集成/` | Pi 集成（含 pi_jev_demo/ 配套）与 DSH 决策协作自根目录迁入；DSH 相对链接已加深一级（../../apps） |
| 第八章 `08_前沿研究/` | jev_mem（真实 API 实测快照，输出勿手改）与 jev_harness（社区评估文档）自 notebooks 根目录迁入；各自 README 为准 |
| 第七章 `07_实战应用/` | 外部 jev-games（lzdFeiFei，无 LICENSE——已署名收录）+ jev-playground 五项目的 vendored 快照；更新时以两个上游仓库为准重新同步 |
| 第六章 `06_模型评测/` | 全部测评内容集中地：PR #6 教程册 + benchmark（自 10_本地模型 迁入）+ 根 llm_eval 多供应商框架（fork 分支收录）——均 Micheal024 作品 |

修改生成器 → 重新生成 → 执行验证，不直接修改 `.ipynb`。重新生成会清空已有输出，历史实验请先另存。
第一至六章的 Notebook 会以“内嵌教程”的形式进入站点，改动后也要重新运行仓库根目录的 `build.py`；
选修两册不进站点，只改它们不需要重建。修改章节 README 或图表后同样要重建。构建器和执行器在各平台都写 LF 换行。
依赖的精确版本范围在 [constraints-foundations.txt](generators/constraints-foundations.txt)，`setup_env.sh` 安装时带上这份约束。

## 第一至三章（七本）验证

七本 Notebook 由同一个 [notebook_support.py](generators/notebook_support.py) 里的 `Chapter` 框架生成：
安装、导入、客户端、连通性测试、离线替身、置信度公式、调用入口 `ts.call` 和附录里的执行记录只有一份定义。
每本 Notebook 自带完整代码，可以独立运行。

### 离线检查

```bash
.venv/bin/python generators/execute_foundations_notebooks.py --mode offline
.venv/bin/python -m pytest tests/test_foundations_notebooks.py
```

执行器逐章启动全新内核，在空工作目录运行，并在离线模式中移除 API 密钥。
离线输出写入 [offline_previews](validation/offline_previews/) 的各章子目录，标题下注明是人工示例；正式文件保留未执行的代码。
执行记录见 [foundations-offline.json](validation/foundations-offline.json)。

离线示例按输入的原文对应（`state_key` 把对象和数组序列化成键）。改动、删除、新增或重排输入之后，`ts.call` 会报出缺少哪一条示例，
不借用别的答案，也不补默认值。鉴权失败（401）只切换一次到离线示例，之后不再发请求；限流、超时等其他错误原样抛出。
Choice 和 Score 的置信度、Score 的期望分都按官方公式从示例分布算出，和真实响应的算法一致。

已完成的本地检查（256 个代码单元离线执行通过；[tests/test_foundations_notebooks.py](tests/test_foundations_notebooks.py)，20 项）：

- 七本都能消费真实 SDK 解析后的响应（本地模拟服务返回通用答案），离线示例也能被 SDK 原样解析，不会被重建成别的分布。
- 模拟 401 之后每本只发一次请求；连通性检查失败时整本直接进入离线示例；服务端的其他错误原样抛出。
- 改动输入后报出示例不匹配。逐条的规则测试：指挥台规则不看模型概率、退款建议检查阈值两侧、请求开关默认关闭、
  分诊只读取当前分支的答案、示例复现官方公布值与加权、三路分流覆盖阈值两侧和 `other`、阈值表每一行都可用、
  换权重不重新请求、门控覆盖每一档、八条路径都可达且工具选择与单位分开。
- 正式 Notebook 与生成器逐字一致；正文没有过时的说法、路径和死链；公开文件不含密钥；离线预览和保存的实测与记录一致。

### 真实执行

先配置启动进程的 `TYPESAFE_API_KEY` 环境变量，然后选择单章试跑：

```bash
.venv/bin/python generators/execute_foundations_notebooks.py --mode live --chapter introduction
.venv/bin/python generators/execute_foundations_notebooks.py --mode live --chapter state --chapter confidence   # 可以重复
```

需要完整验收时，执行七本：

```bash
.venv/bin/python generators/execute_foundations_notebooks.py --mode live
```

一次完整运行包含 **91 次业务请求 + 7 次连通性请求**，不自动重试。单章试跑后可以只重跑改过的章节，报告里其余章节的记录保留。
默认模型配置是官方别名 `jev-latest`，可以通过 `TYPESAFE_DEFAULT_MODEL` 换成带版本的 ID；实际版本以响应和附录里的执行记录为准。

执行器默认 `live`；缺少密钥会在启动内核前停止，也不会自动读取 `.env`。真实执行失败即停止，不能以离线答案填补。
交互教学中的 `auto` 模式只对缺密钥或 401 回退一次，不用于验收。

成功执行会把真实输出写回正式 Notebook，把封面上的验证状态改为“已执行真实 API”，并生成 [foundations-live.json](validation/foundations-live.json)。
执行器检查输出错误、调用来源、结构和密钥泄漏；语义结论仍然需要逐格人工核对。

### 已保存的实测与人工核对

2026-12-14（UTC）用 `jev-1.14.0` 完整执行一次：**91 次业务请求**（另有 7 次连通性检查），输入 token 合计 **44,581**，
错误输出和离线回退均为 0。逐章的请求数、token、日期和模型见 [foundations-live.json](validation/foundations-live.json)。
下表是对保存输出的逐格核对结果；它说明这一次运行的表现，不是准确率评测。每本的离线示例和固定答案负责验证代码分支，
真实样本没有走到的分支单独列出。

| 册 | 业务请求 | 核对到的结果 | 真实样本没有走到的分支 |
|---|---:|---|---|
| 认识 Jev | 4 | 三种原语一次请求；指挥台三条消息：医疗类按代码规则转人工，补给类需要人工的概率 0.81 ≥ 0.7 转人工，FAQ 0.44 不转；两条消息的时限分数因置信度低于 0.5 标为“档位含糊” | 固定答案已验证每条规则分支 |
| System One | 2 | 退款三问 0.98 / 0.96 / 0.98，建议进入退款审核；只改问题 ID 的对照请求返回同一概率 | 固定答案已验证阈值两侧和记录不合规 |
| 状态 | 5 | 字符串、对象、数组三种格式的退款请求概率同为 0.98；材料不足选 `insufficient`，材料完整选 `supported`（0.85） | — |
| 原语 | 27 | 批量 762 个输入 token，逐条五次合计 2,010 个（2.64 倍），五个标签里四个一致；五条严重度里第 4 条置信度最低（0.26）；分类树第一层只保留一个分支 | 升级人工的六条消息没有一条落进 0.2–0.8 的中间带 |
| 置信度 | 22 | 部门路由：自动 3、转人工 1（confidence 0.36）、澄清 1（“你好”选 `other`）；银行四条：直接播报 1、确认后执行 1、转人工 2；三种问法 0.79 / 0.65 / 1.00；粗细类：细类 5、澄清 5 | “待审核”“先核实”“粗类”三档都是 0 条 |
| 应用构建 | 13 | 八条路径观察到 7 条 | `review_spam`：那条工单的垃圾分是 0.29，低于 0.4 的下沿 |
| 架构模式 | 18 | 批量 635 个输入 token，逐条五次合计 1,951 个（3.07 倍），五个答案逐条与批量都相近；两套岗位权重的排名第一、二名互换；路由五条里「。。。」因意图置信度不足转人工 | “请用户确认”“简单投诉”两个分支 |

修改措辞或阈值后需要重新生成并按范围重新执行；改过哪一本就重跑哪一本。

## 实战指南（第四章）验证

18 篇 Cookbook 由 [build_cookbook_notebooks.py](generators/build_cookbook_notebooks.py) 生成，
每篇正文在 `generators/cookbooks/`，安装、客户端、离线替身和调用助手 `ts.call` 只有 [notebook_support.py](generators/notebook_support.py) 里的一份定义。

```bash
.venv/bin/python generators/build_cookbook_notebooks.py                  # 生成全部 18 篇（不带输出）
.venv/bin/python generators/build_cookbook_notebooks.py 09 11            # 只生成指定的几篇
.venv/bin/python generators/execute_cookbook_notebooks.py --mode offline  # 离线预览，不需要密钥
.venv/bin/python generators/execute_cookbook_notebooks.py --mode live     # 需要 TYPESAFE_API_KEY
.venv/bin/python generators/execute_cookbook_notebooks.py --mode live --notebook 04   # 只重跑几篇，其余记录保留
.venv/bin/python -m pytest tests/test_cookbook_notebooks.py
```

离线模式移除密钥，在空工作目录的新内核里运行，输出写到 [offline_previews/04_实战指南](validation/offline_previews/04_实战指南/)，
标题下注明是内置示例。真实模式要求每一篇都有真实请求、没有错误输出、没有退回离线示例，否则不保存这一篇的输出；
成功时把真实输出写回正式 Notebook，并把封面上的验证状态改为“已执行真实 API”。

离线示例按输入的原文对应（文档、片段对、请求、商品等）。改动、删除、新增或重排输入之后，`ts.call` 会报出缺少哪一条示例，
不借用别的答案，也不补默认值。鉴权失败（401）只切换一次到离线示例，之后不再发请求；限流、超时等其他错误原样抛出。

已完成的本地检查（[tests/test_cookbook_notebooks.py](tests/test_cookbook_notebooks.py)，26 项）：

- 18 篇离线全部执行通过，每一份示例都和它的问题对得上：选项键齐全、概率和为 1、Choice 的标签是最大项、
  Choice 的置信度按 `(K × p_max − 1) / (K − 1)` 计算、Score 等于分布的期望、Score 的置信度按官方公式计算。
- 17 篇改动输入后报出示例不匹配，16 篇的空列表不发请求并给出明确提示；7 篇调整顺序后条目不丢、请求次数不变，
  6 篇删除一条后只处理剩下的。
- 逐篇的规则测试：过滤与排序的顺序、实体对齐的门控、RAG 段落路由、引用核查只发送含引文的小节、防护栏在阈值两侧、
  缺键与空值的核对、无年份的 2 月 29 日、`None` 不进入解析函数、束搜索保留次优分支、特征期望、三档分流与四个指标。
- 18 篇在模拟 401 之后都只发了一次请求；连通性检查失败时整篇直接进入离线示例；429 和 500 原样抛出。
- 18 篇都能消费真实 SDK 解析后的响应（本地模拟服务返回通用答案），不会被重建成别的分布。
- 正式 Notebook 与生成器逐字一致，记录与保存的输出一致，公开文件不含密钥。

真实执行：2026-12-14（UTC）用 `jev-1.14.0` 完整执行一次，18 篇共 **102 次实验请求**（另有 18 次连通性检查），
输入 token 合计 **59,092**，错误输出和离线回退均为 0。逐篇的请求数、token、日期和模型见
[cookbooks-live.json](validation/cookbooks-live.json)；离线记录见 [cookbooks-offline.json](validation/cookbooks-offline.json)。
执行成功不等于解释成立：正文里的数字都标明是离线示例或官方来源的数字，真实输出需要对照阅读，
例如层级分类这一次贪心和束搜索走到了同一个叶子，与离线示例里两种方法分道的结果不同。

## 智能家居实验（第五章）验证

Notebook 由 [build_smart_home_notebook.py](generators/build_smart_home_notebook.py) 生成，问题包与房间状态只有一份定义，
在 `smart_home_demo/question_pack.py`。Notebook 和网页共用本地服务的 `/api/health` 与 `/api/jev`：

- 服务进程带 `TYPESAFE_API_KEY` 时，每条指令真实调用 Jev；
- 没有密钥时，只回放 `smart_home_demo/archived_answers.json` 里归档的四条指令，并在输出里标明来源；换一条指令得不到回答。

[archived_answers.json](05_智能家居实验/smart_home_demo/archived_answers.json) 是 2026-12-13 用 `jev-1.14.0` 对同一份问题包的真实响应，
由 `smart_home_demo/archive_answers.py` 在带密钥的服务上生成。归档只供离线回放，不代表之后任何一次调用的结果。

本地回归不联网：[tests/test_smart_home_notebook.py](tests/test_smart_home_notebook.py)（10 项）覆盖请求体带全部问题与判据、
归档恰好覆盖四条示例指令、四条指令各走一条分支、查询 / 未知类别 / 复合指令不采纳任何动作、离线模式标明来源并拒绝其他指令、
实时模式不借用归档、无密钥时 `/api/health` 如实报告、Jev 代理转发请求并返回共用结构、网页有外部资源加载失败的提示。
更新离线示例、启动服务与打开网页的方法见[章节 README](05_智能家居实验/README.md)。
正式 Notebook 在 2026-12-14 带密钥真实执行了一次（`jev-1.14.0`，四条示例指令各走一条分支）；
收尾一格只给出服务日志的文件名，不把运行者机器上的路径写进保存的输出。

## 模型评测（第六章）验证

章首 Notebook 与工程版 `benchmark/notebooks/laya_vs_jev.ipynb` 由同一个 [_build.py](06_模型评测/benchmark/notebooks/_build.py) 生成，
共用向上查找工程目录的路径探测。默认只做本地分析（模拟回答），实时运行需要显式打开开关：

```bash
cd 06_模型评测/benchmark
python3 scripts/prepare_public_tasks.py     # 转换三档题 → tasks/public_all.jsonl，并校验 231 个唯一 ID
./scripts/run_notebook.sh                   # 无界面执行；加 JEV_EVAL_RUN_LIVE=1 才会真实请求（需要 TYPESAFE_API_KEY）
```

在 `main/` 目录运行评测框架离线回归：

```bash
.venv/bin/python -m pytest tests/test_benchmark_llm_eval.py
```

本地回归不联网，真实响应来自 `tests/fixtures/jev_recorded_answers.json`；
[tests/test_benchmark_llm_eval.py](tests/test_benchmark_llm_eval.py)（16 项）用同一组用例分别加载 `benchmark/llm_eval` 和 `llm_eval/llm_eval`
两份代码。覆盖：两份共享模块逐字相同、参照基线不依赖被测模型、常量基线在一份划分上拟合再在另一份上评分、
缺轴时综合分的处理、覆盖与有效回答分开、未知成本与已知零费分开、延迟只统计成功请求、错误行带已结算费用、
预留额按请求大小、停止的运行只续跑未尝试的题、适配器发送题库原始判据、已记录答案原样传递、
缺分布时记为无效而不合成、账本文件锁跨进程、题库准备出 231 个唯一任务。

2026-12-13 的实时运行（`jev-1.14.0`）跑满 231 题，逐题记录在 `benchmark/runs/notebook-demo/jev-native-20261213/`：
231 条有效回答，答对 201 题。完整口径与读表注意事项见[章节 README](06_模型评测/README.md)；
历史快照的图表由 [render_jevbench_snapshot.py](06_模型评测/benchmark/scripts/render_jevbench_snapshot.py) 生成，
首图先给全题正确产出与任务去向，再给条件准确率、延迟和成本。

## 验收口径

“已保存实测”和“完成正式验收”是两件事。正式验收需同时满足：真实调用数为正、离线调用数和错误输出为零、输出与解释一致、公开文件不含密钥。
下表是各章当前状态；改过生成器、问题或阈值之后，对应范围要重新执行。

| 范围 | 已保存实测 | 状态 |
|---|---|---|
| 第一至三章七本 | 2026-12-14，`jev-1.14.0`，91 次业务请求 | 已执行并逐格核对，见上表 |
| 第四章 18 篇 | 2026-12-14，`jev-1.14.0`，102 次实验请求 | 已执行；解释与输出的一致性靠逐篇阅读，不能以执行成功代替 |
| 第五章 | 2026-12-13 归档，2026-12-14 正式 Notebook 真实执行，`jev-1.14.0`，四条示例指令 | 输出已逐格核对；离线回放和分支逻辑有回归测试，浏览器、语音和 3D 效果未验收 |
| 第六章 | 2026-12-13，`jev-1.14.0`，231 题 | 题库与接口已验证；其余四个 provider 没有在修正后重跑 |
| 选修·图像输入 | 2026-12-14，`jev-1.14.0`，15 次业务请求 | 已执行并逐格核对，见下节 |
| 选修·Box 定位 | 2026-12-14，`jev-1.14.0`，7 次业务请求 | 已执行并逐格核对，见下节 |

每个发现记录日期、实际模型、state、问题版本、输出、解释及是否要修改问题；各章附录的 JSON 保留实际调用来源。
若 `COVERAGE.missing` 仍有分支：先写下预期与理由，再追加几句试句，保留每次返回；仍未出现就记为“本次样本未观察到”。
按返回结果挑选的试句不能再作为无偏准确率测试集；准确率、漏检和覆盖率需要独立标注的留出数据。

## 图像输入实验（选修）

第六册由独立生成器维护，旧批量入口支持 `build_image_box_notebooks.py --chapter images`。在 `main/` 运行：

```bash
.venv/bin/python generators/build_images_notebook.py
.venv/bin/python generators/execute_images_notebook.py --mode offline
.venv/bin/python -m unittest discover -s tests -p 'test_images_notebook.py' -v
.venv/bin/python generators/execute_images_notebook.py --mode live --env-file ../.env
```

正式文件有输出时须先归档再用 `--force`。离线执行在干净内核、空工作目录完成，使用人工完整响应，
输出另存 `validation/images/06_图像输入.offline.ipynb` 与 `offline.json`。实时模式缺密钥或意外失败即停止，
不回退；默认 15 次业务请求、23 个问题，另有 2 次核对原因的 HTTP 400 探针。
预期协议拒绝不是错误输出，也不能用任意 Exception 冒充。`.env` 仅由执行器安全解析，不进入发布内容。

[素材清单](02_核心概念/scenes/images_manifest.json)保存哈希、尺寸与可见事实，
[旧输出](02_核心概念/images_records/legacy-before-20261017.json)只作为修订依据。
程序画图的关系标签与照片的目视标签分别解释，不能用生图提示词为发送者意图提供真值。
2026-10-17 重整为可见事实和图案匹配实验，补齐三种图像位置，纠正贴纸配字与 Score 从 0 编码的解释，
当日完成第一版真实执行（记录见 [live-20261017.json](02_核心概念/images_records/live-20261017.json)）。
2026-12-14 重做预览图后重新生成并再次真实执行：27 个代码单元，15 次业务请求、23 个问题及 2 次预期 HTTP 400，
输入 token 合计 48,945，实际模型均为 `jev-1.14.0`，离线回退与错误输出为 0。逐格输出核对见
[实测归档](02_核心概念/images_records/live-20261214.json)，其中同图共享 / 重复放置分别为 3,376 / 6,331 个输入 token，
是固定请求的观察，不是通用成本公式。两次运行有 13/15 次请求的答案逐字相同。亮度任务未观察到差异；
打开帧的 Score 期望 1.60、confidence=0.40，保留这项等级不确定性，不能仅凭 Noul 命中宣称所有视觉判断都可靠。

预览图的高度随最高的缩略图走，每张图下方标出素材 key（贴纸再加一行配字），不再留固定空白。
标签用系统里的中文字体，找不到时只显示英文 key。

## Box 定位实验（选修）

第七册独立生成，避免修改 Box 时清空第六册的历史输出。在 `main/` 运行：

```bash
.venv/bin/python generators/build_box_notebook.py
.venv/bin/python generators/execute_box_notebook.py --mode offline
.venv/bin/python -m unittest discover -s tests -p 'test_box_notebook.py' -v
```

如果正式文件已有输出，生成器会停止；先另存实验再加 `--force`。旧批量入口支持
`build_image_box_notebooks.py --chapter box`，调用同一个 Box 生成器。

离线执行在空工作目录的新内核完成，移除 API 密钥，通过 `JEV_BOX_DIR` 显式指定素材目录。
输出副本为 `validation/box/07_box定位.offline.ipynb`，记录为 `validation/box/offline.json`；
正式 Notebook 保持未执行，人工数据不能作为真实 API 验收证据。无需密钥可以先读[完整离线预览](validation/box/07_box定位.offline.ipynb)。

实时验收使用 `execute_box_notebook.py --mode live`，需要进程环境中的 `TYPESAFE_API_KEY`。
密钥保存在项目根目录 `.env` 时，可在 `main/` 运行：

```bash
.venv/bin/python generators/execute_box_notebook.py --mode live --env-file ../.env
```

`--env-file` 只解析单行 `TYPESAFE_API_KEY` 或本项目已有的 `jev-key`，读入进程环境，不执行配置内容。
默认 7 次业务请求、17 个问题，禁用自动重试；异常停止，成功才写回正式文件与 `validation/box/live.json`。
记录保存实际返回模型、问题、响应、token 用量、参数及素材哈希，不包含密钥。

2026-10-17 修订保存了[旧版文本输出](02_核心概念/box_records/legacy-20261016.json)，
并在[参考标注](02_核心概念/scenes/box_annotations.json)中明确人物衣鞋、画面截断和单人标注限制。
受控矩形的参考框由绘图函数产生，两张照片风格场景素材使用版本化的人工参考标注，两类任务分别报告；
场景标注经过目视复核但不是独立金标，合照包含远处的人，缺失负例改为从受控画面移除目标。
“一问一框”是输出形状约束，不能推导成“只能框一个人”；并集和扩边均需检查覆盖与面积代价。
第一版于 2026-10-17 完成真实执行，记录保存在 [live-20261017.json](02_核心概念/box_records/live-20261017.json)。
2026-12-14 重做叠框图后重新生成并再次真实执行：27 个代码单元，7 次业务请求、17 个问题，输入 token 合计 15,796，
实际模型均为 `jev-1.14.0`，离线调用与错误输出均为 0。逐格核对了指标、表格、画框与应用动作，记录见
[实测归档](02_核心概念/box_records/live-20261214.json)，本地回归见 [tests/test_box_notebook.py](tests/test_box_notebook.py)（7 项）。
四张受控正例平均 IoU=0.882（0.827–0.937），缺失负例被跳过；戒指盒 confidence=0.95 而框覆盖率只有 0.938；
双人裁剪因右侧人物 confidence=0.26 进入复核；受控正例未触发低置信扩边（最低 confidence=0.85）。保留这些缺口，
不把执行成功等同于全部策略有效。两次运行的定性观察一致，逐图数值略有不同。

叠框图把图例和标题画在图内：品红虚线是参考框，橙色虚线是第二个参考框，亮青色实线是模型预测，黄色点划线是候选裁剪，
线型与颜色一起区分，每条线带深色衬边，图例只列出图中出现的框。图例文字用系统里的中文字体，找不到时改用英文并省略标题。

## 贡献说明

原简介、快速开始、AI 入门、System One、状态、应用构建及应用场景七章由**荞麦**编写，来源于 `jev-cookbook-qiaomai`；
其中简介、快速开始与 AI 入门已合并为第一章“认识 Jev”。
合入后统一使用本仓库的目录与章节样式，保留原有教学案例、学习目标、练习和来源引用。

## 多模态实验室的生成与站点交接

课程基线为 `46f8bad`。第零章已正式落入 `main/00_开始之前/README.md`（含 `.env.example` 与多环境隔离说明，`site/setup-guide.md` 保留为站点回退）。MM 位于第五与第六章之间，01–11 的正式编号按原路径保留。

| 模块 | 文件责任 |
|---|---|
| 视觉基础三册 | 多模态入口、M1/M2/M5、`build_mm_lessons.py`、验收规则与原创素材 |
| 界面定位课 | M2b、`build_mm_computer_use.py`、定位计算、几何与屏幕练习 |
| 课程站整合 | 根和教程总览、课程站配置与构建、中文参考页、整合与发布检查 |

在仓库根执行两个生成器，再使用 Python 3.10+ 的 Jupyter 内核执行四册（四册内置目录探测，可从仓库根、`main/` 或实验室目录运行）。
生成与复算 PNG 字节时使用 Python 3.11 和 Pillow 12.3。

```bash
python main/generators/build_mm_lessons.py
python main/generators/build_mm_computer_use.py
(cd main/MM_多模态决策实验室 && shasum -a 256 -c data/assets.sha256)
python -m pytest main/tests/test_mm_lessons.py main/tests/test_mm_grounding.py
python build.py --check
python -m pytest main/tests/test_course_routes.py
```

[多模态实验室](MM_多模态决策实验室/README.md)区分历史摘要与人工练习。
后续规划将提供统一的 `decision_lab` 接口（安装、运行模式与输入标识）并接入 Jev、OpenAI、Google 三家适配；
已核验的历史摘要不可替作统一接口的回放命中。第零章完整开通指南与第六章多模型归档整合仍在规划中。

2026-12-23 原生接口联调共 7 次：OpenAI、Google 的文本多问和图像 Choice 均成功；当日 Jev 三项及不带密钥的模型列表返回 HTTP 451（地区不可用）。
2026-12-25 在可用网络下完成 Jev `jev-1.16.0` 实时补跑：`GET /v1/models` 返回 HTTP 200，文本多问（518 input token）、工位图 Choice/Noul（986 input token）、同一图三目标 Box（896 input token）全部返回 HTTP 200，响应模型均为 `jev-1.16.0`，合计 2,400 input token；三个已知参考框中心 3/3 命中（`progress_bar` IoU 0.7594、`lamp` 0.6939、`laptop` 0.8918）。
脱敏测量记录另存于 `MM_多模态决策实验室/data/jev_live_smoke_20261225.json`；发布时仍需对照组级表、Notebook 和站点，并确认所引 2026-12-17 历史归档统计和图形的对外范围。

### 与后续路线图的关系

| 路线 | 本期对应 |
|---|---|
| 跨模型决策对比 | 由双家扩为 Jev、OpenAI、Google 三家，文本与单图保持独立判据。当前多模态四册只使用历史统计和自制练习，统一 API 接入在适配器联调后接续。 |
| 多模态课程扩展 | M1、M2、M2b、M5 作为视觉选修。M3 原音、M4 视频、原生 PDF 与跨媒体时间序列保留在后续路线图。 |
