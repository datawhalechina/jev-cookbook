# 第零章 · 开始之前

> 跑通第一条请求前，先花 3 分钟确认三件事：**选哪条学习路线**、**环境有没有隔离好**、**Jev API Key 有没有正确加载进进程环境**。

---

## 一、先选学习路线（零门槛 vs 在线实测）

| 你的情况 | 下一步 | 是否需要 API Key |
|---|---|---|
| 手头没有 API Key，或只想先看流程 | 直接打开[离线模拟版](../offline/README.md)（第一至五章共 28 本，内置示例跑通全部分支） | 不需要 |
| 只想体验多模态视觉题与 Box 几何复盘 | 直接打开[多模态决策实验室](../MM_多模态决策实验室/README.md)（`M1`、`M2`、`M2b`、`M5` 均可本地零费用运行） | 不需要 |
| 已申请 Jev API Key，想跑真实请求 | 按下文配好环境与 `.env`，再从[第一章 认识 Jev](../01_认识Jev/README.md) 开始 | 需要 `TYPESAFE_API_KEY` |
| 想看四模型对照与基准评测 | 先看[多模态决策实验室](../MM_多模态决策实验室/README.md)，再到[第六章 模型评测](../06_模型评测/README.md)（默认读取归档，不联网） | 可选 |

---

## 二、多环境怎么配置与隔离（防依赖冲突）

本仓库包含基础教程、多个应用项目、Agent 集成工程和本地训练代码。**不要把所有依赖装进同一个 Python 环境**——按下面 4 层分工各建各的环境，最不容易翻车：

| 环境层级 | 推荐位置与要求 | 覆盖章节 |
|---|---|---|
| **1. 主教程环境** | `main/.venv`（Python **3.11 / 3.12**，SDK 要求 **≥ 3.10**） | 第 0–6 章、多模态决策实验室、第 9 章 Pi Notebook |
| **2. 第 7 章实战应用** | 按 `07_实战应用/app/<子项目>/` 各自建独立 `.venv` | 第 7 章 12 个游戏、控制与浏览器应用 |
| **3. 第 9 章 DSH 完整工程** | 独立 **Node.js 24+** 环境（见[工程说明](../../apps/dsh-jev-decision/README.md)） | DSH 完整会话（仅跑 Notebook 归档回放用主教程环境即可） |
| **4. 第 10 章 Laya 本地微调** | 独立 Linux + CUDA 训练环境（见[微调说明](../10_本地模型/FINETUNING.md)） | Laya 数据构造、SFT / LoRA / RLCD 与本地服务 |

### 创建主教程环境的 3 种方式（任选其一）

以下命令均在仓库的 **`main/` 目录**下执行。

#### 方式 1（推荐）：`uv`

- **macOS / Linux**：直接运行一键脚本：
  ```bash
  cd main
  ./setup_env.sh
  ```
- **Windows PowerShell**：
  ```powershell
  cd main
  uv venv .venv --python 3.11
  uv pip install --python .venv\Scripts\python.exe -r requirements.txt -c generators/constraints-foundations.txt
  uv pip install --python .venv\Scripts\python.exe pip   # uv 默认不带 pip，补装后 Notebook 里的 %pip 不会报错
  ```

#### 方式 2：原生 `python -m venv`

> ⚠️ macOS 系统自带的 `python3` 通常是 3.9，装不上 `typesafe-sdk`。请先确认版本号 ≥ 3.10。

- **macOS / Linux**：
  ```bash
  cd main
  python3 -m venv .venv
  .venv/bin/pip install -U pip
  .venv/bin/pip install -r requirements.txt -c generators/constraints-foundations.txt
  ```
- **Windows PowerShell**：
  ```powershell
  cd main
  py -3.11 -m venv .venv
  .venv\Scripts\python.exe -m pip install -U pip
  .venv\Scripts\python.exe -m pip install -r requirements.txt -c generators/constraints-foundations.txt
  ```

#### 方式 3：`conda` / `mamba`

如果你平时用 Anaconda / Miniconda 管理多环境，请新建独立环境，**不要装进 `base`**：

```bash
conda create -n jev-cookbook python=3.11 -y
conda activate jev-cookbook
cd main
python -m pip install -r requirements.txt -c generators/constraints-foundations.txt
python -m ipykernel install --user --name jev-cookbook --display-name "Python (jev-cookbook)"
```

### 多环境防翻车自检

打开 Jupyter Lab 或 VS Code 后，先选对内核（`main/.venv` 或 `Python (jev-cookbook)`），再在第一个代码格跑这两行核对解释器路径：

```python
import sys
print(sys.executable)
```

看到路径里带 `main\.venv`、`main/.venv` 或 `envs/jev-cookbook` 就对了。如果看到系统 `/usr/bin/python3` 或 `conda base`，说明内核选错，切完内核再运行。

---

## 三、如何把 Jev API Key 配到 `.env` 并正确加载

> **最常见翻车点**：只把 Key 写进了 `.env` 文件，却没有把它加载进启动 Jupyter 的进程环境。**主线 Notebook 默认只读 `os.environ["TYPESAFE_API_KEY"]`**，不加载依然会提示缺少密钥。

### Step 1：申请 API Key

登录 [TypeSafe 控制台](https://console.typesafe.ai/keys) 创建一枚 API Key（格式通常为 `apikey_...`）。请像保管密码一样保管它，不要截图发群或写进 Notebook 代码格。

### Step 2：复制 `.env.example` 创建 `.env`

在仓库根目录（或 `main/` 目录）复制一份模板 [`.env.example`](.env.example)，改名为 `.env`：

- **macOS / Linux**：
  ```bash
  cp main/00_开始之前/.env.example .env
  ```
- **Windows PowerShell**：
  ```powershell
  Copy-Item main\00_开始之前\.env.example .env
  ```

用编辑器打开 `.env`，填入你的 Key（**等号两侧不要加空格，也不要加多余引号**）：

```dotenv
TYPESAFE_API_KEY=apikey_你的真实密钥
TYPESAFE_DEFAULT_MODEL=jev-1.16.0
```

> 仓库 [`.gitignore`](../../.gitignore) 已屏蔽 `**/.env`，`.env` 不会被 `git add` 提交；但请不要把密钥复制到任何 `.md`、`.ipynb` 或日志文件中。

### Step 3：把 `.env` 加载进当前终端 / 编辑器

- **macOS / Linux（bash / zsh）**：
  ```bash
  set -a && source .env && set +a
  main/.venv/bin/jupyter lab
  ```
- **Windows PowerShell**：
  ```powershell
  Get-Content .env | ForEach-Object {
    if ($_ -match '^\s*([^#][^=]+?)=(.*)$') {
      [Environment]::SetEnvironmentVariable($matches[1].Trim(), $matches[2].Trim(), 'Process')
    }
  }
  main\.venv\Scripts\jupyter.exe lab
  ```
- **VS Code / Cursor（自动加载）**：在工作区 `.vscode/settings.json` 中加上：
  ```json
  {
    "python.envFile": "${workspaceFolder}/.env"
  }
  ```
  修改后重启 Jupyter 内核（Restart Kernel）生效。

**安全自检（只打印 `True / False`，不泄露明文密钥）：**

```python
import os
print("TYPESAFE_API_KEY 已加载:", bool(os.environ.get("TYPESAFE_API_KEY")))
```

### Step 4：3 行代码验证连通性

```python
import os
from typesafe_sdk import Noul, TypeSafeClient

with TypeSafeClient(api_key=os.environ["TYPESAFE_API_KEY"], model="jev-1.16.0") as client:
    r = client.system_one("你好，请问订单什么时候发货？", {"is_logistics": Noul(instructions="用户在问物流吗？")})
    print(r.model, r.nouls["is_logistics"].noul, r.usage.input_tokens)
```

看到回显 `jev-1.16.0`、一个 `0–1` 之间的概率和正整数 token 数，说明环境和 Key 都已打通！

### 常见报错速查

| 报错 / 现象 | 常见原因 | 解决办法 |
|---|---|---|
| `未配置 TYPESAFE_API_KEY` | 只写了 `.env` 没加载到当前终端/内核 | 回到 Step 3 加载后**重启 Jupyter 内核** |
| `HTTP 401` / `403` | Key 填错、过期、多余空格/引号，或控制台未启用 API | 检查 `.env` 格式，或到控制台重新生成 Key |
| `HTTP 429` | 超过速率限制（TPM / RPM） | 降低并发或稍等重试；SDK 默认支持退避 |
| `HTTP 451` | 当前网络出口地区受限 | 切换可用网络环境，或先改跑[离线模拟版](../offline/README.md) |
| `ModuleNotFoundError: typesafe_sdk` | Jupyter 选错了环境内核 | 用 `sys.executable` 核对内核，切换到 `main/.venv` 或 `jev-cookbook` |
| `Pillow` / `%pip` 报错 | `uv` 虚拟环境未装 `pip` 或 Pillow 版本过旧 | 执行 `uv pip install pip "Pillow>=10.1"` |

---

## 会员额度与 API 用量

使用在线实验前，请到所选服务的开发者控制台核对项目、API 余额与配额。消费产品的会员权益、API 项目额度和账单各有独立条件，请以开发者页面为准。

- **TypeSafe（Jev）**：[TypeSafe 控制台](https://console.typesafe.ai/) · 标准价每百万输入 token `0.042` 美元、输出免费（`jev-1.16.0` 截至 `2026-12-31 UTC` 首发活动价为 `0.021` 美元，美国限定端点 `api.us.typesafe.ai` 按适用费率 `1.1×` 计费；跑完第一章只需几美分以内）。
- **OpenAI（GPT-6 Luna Decisions API）**：[OpenAI API 用量](https://platform.openai.com/usage)
- **Google（Gemini Decision 2）**：[Google API 计费说明](https://ai.google.dev/gemini-api/docs/billing)

一切就绪后，进入[第一章 · 认识 Jev](../01_认识Jev/README.md) 发出你的第一次多问题决策调用！
