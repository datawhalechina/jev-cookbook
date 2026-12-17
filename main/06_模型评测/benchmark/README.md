# Laya vs Jev — JevBench 式评测

> 用同一套评测框架，在托管的 **Jev**（TypeSafe AI）和可选的本机 **Laya**（开源 typed-decision 模型）上跑
> JevBench v1.1 + v1.2 的公开题（231 道），依次比较覆盖率、准确率、校准、延迟与费用。

## 它是什么 / 不是什么

| 它是 | 它不是 |
|---|---|
| **native 端到端评测**：Jev API 与 Laya serve 都接收 `{state, questions}`，直接返回概率分布，runner 不解析自然语言 | 一个聊天偏好评测 / leaderboard |
| 一本默认不联网、可按开关实时运行的 notebook，加一套带预算账本的 runner | 一个产品化 SaaS / 排行服务 |
| 一个**教学简化分**：四个轴取等权几何平均，合成方式参考上游 JevBench v1.3.0 | 官方榜单的复刻（差别见「评分」一节） |

## 评测范围

| 项目 | 值 |
|---|---|
| 模型 | **Jev**：请求 `jev-latest`，实际版本以响应的 `model` 字段为准（2026-12-13 实测返回 `jev-1.14.0`）。**Laya** 是可选对照，需要本机服务在线 |
| 题集 | `tasks/` 下的三档原始题（easy 48 + original 72 + hard 111，共 231，MIT），由脚本现场转换并校验 |
| 模式 | `native`：两者都直接返回概率分布 |
| 预算 | 每一轮、每个 runner 一份账本；notebook 里 `cap_usd=2.0`。只有 Jev 产生 API 费用 |

## 怎么跑

```bash
cd main/06_模型评测/benchmark

# 题库（可选）：notebook 发现缺题库时会自己执行这一步
python3 scripts/prepare_public_tasks.py          # 转换三档题 → tasks/public_all.jsonl，并校验 231 个唯一 ID

# 两本 notebook 由同一个脚本生成；改内容先改它
python3 notebooks/_build.py

# 默认不联网：mock 走通链路 + 分析仓库自带的运行归档
./scripts/run_notebook.sh

# 实时跑 231 题（需要 TYPESAFE_API_KEY，写在 .env 或环境变量里）
JEV_EVAL_RUN_LIVE=1 ./scripts/run_notebook.sh
```

Laya 对照（可选）：

```bash
./scripts/start_laya_serve.sh                    # 需要 LAYA_MODEL_DIR；代码与依赖在 main/11_知识库/jev-cookbook/laya-model
curl -s http://127.0.0.1:8811/healthz
./scripts/stop_laya_serve.sh
```

或者不用脚本，直接开 notebook：

```bash
jupyter lab notebooks/laya_vs_jev.ipynb          # 或上一级目录的 01_模型评测.ipynb，两本正文相同
```

## 怎么读结果

先看覆盖，再看准确率，最后才是四个轴和综合分。`summary.json` 的主要字段：

| 字段 | 含义 |
|---|---|
| `n_tasks` / `n_results` / `n_unattempted` | 计划题数 / 写了记录的题数 / 因提前停止而没有发送的题数 |
| `n_scorable` / `n_valid` | 有金标的回答数 / 概率分布完整且合法的回答数 |
| `accuracy` | 条件准确率：只在可评分的回答上计算。没答的题不进分母，所以它必须和覆盖率一起读 |
| `valid_coverage` / `all_task_accuracy` | 有效回答占全部计划题的比例；答对的题占全部计划题的比例 |
| `majority_class_accuracy` | 各 family 众数在样本内的频率。它描述标签分布，**不是**一个可以照着预测的策略，也不是准确率的下限 |
| `reference_baselines` | 与被测模型无关的参照：上面的众数频率、有多少题的选项里根本没有该众数、按 (family, 标签集) 分组的常量预测、逐题均匀随机 |
| `brier` / `ece` / `ece_bins` | 多分类 Brier；top-label 置信度的 10 桶 ECE 及各桶计数 |
| `p50_s` / `p95_s` | 成功请求的端到端延迟（秒，含网络）。出错和未尝试的请求不计入 |
| `cost_usd_total` | 已知价格部分的费用合计（实测 token × 公开单价） |
| `cost_unknown_rows` / `cost_usd_complete` | 价格未知的行数；是否每一行都有价格 |
| `jevbench_score` | 四个轴与教学简化分，见下 |

一次运行的逐题记录在 `results.jsonl`，每一行带 `status`（`ok` / `invalid` / `error` / `unattempted`）、
`probs`、`usage`、`cost_usd` 和判分字段。**缺答、未尝试、价格未知都保留为 `null` 或单独的计数，不写成 0。**

## 评分：教学简化分

本地综合分在 **231 道公开题**上计算，合成方式参考上游 JevBench v1.3.0：

```
Intelligence = (accuracy - chance) / (1 - chance)          → 0–100
Calibration  = 100 - 100·ECE                                → 0–100
Speed        = 100 - 20·log10(p50_s / 0.1s)                → 0–100
Cost         = 100 - 30·log10($ per 1k decisions / $0.001)  → 0–100

综合分 = 等权几何平均(Intelligence, Calibration, Speed, Cost)
          Intelligence < 50 时再乘 (Intelligence / 50)²
```

- `chance` 取 `1 / max_label_set_size`；每千题费用的分母是计划题数，不是这次运行碰巧写出的行数。
- **任何一轴未知时综合分记为 `null`（显示为 n/a），不参与排名**；已有的轴仍然列出，供诊断。
- 价格未知的路由（没有公开单价）没有 Cost 轴；自托管路由的单价是已知的 0，Cost 轴为 100。
  两者不同：前者是「不知道」，后者是「不花钱」。电费和机器占用两种情况都不计。
- 它与官方榜单不是同一个数：上游按分层校正随机基线、用目标分布拟合校准轴、速度轴同时计入 p50 与 p95，
  并且在 v1.4.0 改成了调和平均；公开的 231 题也不含密封题。`jevbench_score.basis` 固定为
  `teaching_simplification_reference_v1.3.0`。

## 评测纪律

- **先预留，后发送**：每题发出前，账本按适配器对这条请求给出的 token 上界预留费用，返回后按实际用量结算。
  实际计费高于预留额时账本停止运行（`settlement_exceeded_reservation`）。预留额来自请求本身的大小，
  不是固定估值：公开题里短的不到 400 个输入 token，长的条款题超过 4000。
- **不重试、不换模型、不修补答案**：401 / 403 / 429 立即停止，连续 20 个基础设施错误也停止。
  停止后余下的题记为 `unattempted`，仍留在 231 题的分母里；下次在同一目录重跑时只补发这些题。
- **分布原样传递**：Choice / Score 用服务端返回的 `probabilities`，Noul 用 `noul`；题库的判据原文随请求发送。
  分布缺失或不完整时记为 `invalid`，不在本地重建。
- **账本互斥**：每次读写账本都持有文件锁（POSIX 用 `fcntl.flock`，Windows 用 `msvcrt.locking`），
  两个进程不会花同一份预算。

## 文件清单

```
benchmark/
├── README.md                      ← 本文件
├── requirements.txt               ← 评测框架与 notebook 的依赖
├── .env.example / .env            ← TYPESAFE_API_KEY（.env 不入库，notebook 只做 setdefault）
├── tasks/                         ← easy / original / hard 原始题（入库）；转换产物不入库
├── llm_eval/                      ← 评测框架（与 ../llm_eval/llm_eval 共享的模块逐字节相同）
├── scripts/
│   ├── convert_jevbench.py        ← 单档转换
│   ├── prepare_public_tasks.py    ← 转换 + 合并 + 校验题库
│   ├── fetch_public_tasks.sh      ← 从上游刷新三档原始题（平时不需要）
│   ├── start_laya_serve.sh        ← 后台启动 Laya serve
│   ├── stop_laya_serve.sh         ← 停止 serve
│   └── run_notebook.sh            ← 无界面执行 notebook
├── notebooks/
│   ├── _build.py                  ← 生成两本 notebook
│   ├── laya_vs_jev.ipynb          ← 工程内的一本
│   └── laya_vs_jev_executed.ipynb ← 产物（不入库）
└── runs/
    ├── notebook-demo/real/        ← 2026-09 的归档（入库；修复前的运行，只用来说明读数方法）
    ├── notebook-demo/<RUN_ID>/    ← 实时段每一轮的产物
    └── smoke-mock*/               ← mock 冒烟
```

`raw/`（原始请求与响应）、`run*.log` 和图表缓存不入库；`results.jsonl`、`summary.json`、`ledger.jsonl` 入库，
一次运行可以对照它的逐题记录复查。

## 自带归档说明

- `runs/notebook-demo/real/jev`：修复前的适配器（Score 判据被换成数字、分布由本地重建）。第 122 题的实际计费
  高于当时按 2000 token 估算的预留额，账本停止，其后 110 题未尝试。它的条件准确率只在答过的 121 题上计算。
- `runs/notebook-demo/real/laya-local`：Laya 服务没有启动，前 20 次请求连接被拒后停止，没有一条有效回答。
- `runs/notebook-demo/jev-native-20261213/jev`：2026-12-13 用修复后的适配器实时跑满 231 题
  （`results.jsonl` 里有逐题记录）。

## 本地测试

```bash
cd main
python -m pytest tests                 # 含第六章回归；不联网，真实响应来自 tests/fixtures/
```

`tests/test_benchmark_llm_eval.py` 同时加载两份框架拷贝，任何一份落后于另一份都会失败；
共享模块的改动要同步到 `llm_eval/` 和 `../llm_eval/llm_eval/`。

## 怎么解读 Laya 与 Jev 的差异

- **Laya** 是开源模型，自托管，没有按请求计费；延迟取决于本机设备。
- **Jev** 是 TypeSafe AI 的托管服务，按输入 token 计费；延迟包含网络与服务端排队。
- 两类输出都是 `native` 分布，校准指标可以放在一起看；但两边的延迟和费用口径不同，
  综合分里这两轴的比较要连同运行环境一起读。

## 限制与边界

- 231 道公开题以英文短决策为主，是一次 pilot，不是普查；上游另有可能不公开的密封题。
- 不同机器、不同时间的延迟不可直接横向比较。
- 费用只计 API 账单，不计电费与机器占用。

## License

本目录代码：MIT。Laya checkpoint：Apache-2.0。Jev API key：仅本机使用。JevBench 公开题：MIT。
