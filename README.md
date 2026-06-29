# Coding Agent Mini Harness

一个基于 LangGraph 的最小 Coding Agent Harness。它接收 Python 代码修复任务，以真实 `pytest` 结果为依据，完成错误分析、代码定位、修改计划、安全编辑、有限重试和最终报告生成。

本项目的重点不是“让模型写代码”，而是实现包围模型的控制系统：State 契约、Node 编排、Tool 封装、Guardrail 权限边界、Verifier、Retry Loop 与 Trace。

## 已实现能力

- 使用 LangGraph 编排完整代码修复流程
- 调用 DeepSeek V4 Flash 分析错误、规划修改并生成候选内容
- 仅在指定项目根目录内读取、搜索和写入文件
- 仅允许编辑 `.py` 文件
- 仅允许执行当前 Python 解释器的 `python -m pytest`
- 使用真实测试结果验证修复，不采用模型的自我判断
- 测试失败时携带最新状态进入下一轮修复，并受最大次数限制
- 输出结构化 Trace 日志
- 生成包含测试证据、修改计划和 Git Diff 的最终报告
- 使用单元测试、Graph 测试、CLI 测试和端到端 Smoke Test 验证 Harness

## 工作流

```text
START
  │
  ▼
Initial Tester ──测试通过──────────────► Verifier
  │                                      │
  │ 测试失败                             │ 通过或达到重试上限
  ▼                                      ▼
Analyzer → Searcher → Context Loader → Planner
                                      │
                                      ▼
Editor → Apply Edits → Verification Tester
                           ▲              │
                           │              ▼
                           └── Analyzer ◄─ Verifier
                              仍失败且未达到上限

Verifier ──结束条件满足──► Reporter ──► END
```

初始测试已经通过时，Graph 会跳过模型分析和文件编辑，直接验证并报告。修复后的测试失败时，Graph 只有在尚未达到 `max_repair_attempts` 时才返回 Analyzer。

## 核心概念

### State：节点之间的数据契约

`AgentState` 保存任务、项目根目录、测试记录、分析结果、相关文件、代码上下文、修改计划、候选修改、已编辑文件、验证结果和最终报告。

State 不是一个可以被任意节点随意修改的全局变量。每个 Node 读取所需字段，只返回自己负责的部分更新。例如 Tester 只追加测试结果，Verifier 只写入验证结论，Reporter 只生成最终报告。这能减少节点耦合，也让测试和排错更直接。

### Node：决定当前步骤做什么

Node 是工作流中的业务步骤，例如 Analyzer、Planner、Tester。Node 可以读取 State、调用模型或 Tool，并返回 State 的部分更新。Graph 根据 Node 的结果决定下一步。

### Tool：执行具体动作

Tool 封装文件读取、代码搜索、文件写入、命令执行和 Git Diff。Tool 不决定流程方向，只执行一个边界清晰的动作。

### Guardrail：约束 Agent 能做什么

Guardrail 是 Harness 的安全边界，而不是提示词建议：

- Path Guard 解析真实路径，阻止绝对路径、`..` 越界和符号链接逃逸。
- Command Guard 只允许精确的 pytest 命令，并使用 `shell=False` 执行。
- Edit Guard 只允许编辑 `.py` 文件。
- Apply Edits 只接受计划内文件，并在写入前检查磁盘内容是否发生变化。

即使模型输出错误或恶意内容，真正产生副作用的 Tool 仍必须通过这些确定性检查。

### Verifier：依赖外部事实

Verifier 只检查最新一次 pytest 的真实退出码。模型认为“已经修好”不能作为成功证据；只有测试退出码为 `0`，流程才会报告成功。

### Retry Loop：有上限的修复循环

一次修复尝试包括分析、搜索、加载上下文、规划、生成修改、应用修改和重新测试。验证失败后，Graph 会带着最新 State 开始下一轮，但不会超过 CLI 配置的最大修复次数，因此不存在无界循环。

### Trace：观察实际执行路径

每个关键 Node 都会输出一行 JSON Trace，包括 UTC 时间、节点名、事件和非敏感摘要。它可以回答“执行到了哪里”“哪个节点失败”“测试跑了几次”，并且不会把 API Key 写入日志。

## 项目结构

```text
mini-coding-agent/
├── agent/
│   ├── state.py                 # State 与结构化数据类型
│   ├── graph.py                 # LangGraph 节点、边和条件路由
│   ├── llm/deepseek.py          # DeepSeek 客户端边界
│   ├── nodes/                   # 各业务步骤
│   ├── tools/                   # 文件、命令、搜索和 Git 操作
│   ├── guardrails/              # 路径、命令和编辑权限
│   └── traces/trace_logger.py   # JSON Trace
├── sandbox_projects/
│   └── bug_project_1/           # 带故意错误的演示项目
├── tests/                       # Harness 自动化测试
├── main.py                      # CLI 入口
├── requirements.txt
└── pytest.ini
```

## 环境要求

- Python 3.14（项目已在 Python 3.14.3 验证）
- Git（最终报告通过 Git 基线生成 Diff）
- DeepSeek API Key

## 安装

在项目根目录执行：

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

确认当前使用的是项目虚拟环境：

```bash
which python
python -c 'import openai, langgraph; print(openai.__version__)'
```

## 配置 API Key

不要把 Key 写入 Python 源码。当前项目不自动加载 `.env`，运行进程必须能从环境变量读取 `DEEPSEEK_API_KEY`。

临时导出到当前终端：

```bash
export DEEPSEEK_API_KEY='你的新 Key'
```

如果本地使用 `.env`，可写入：

```text
DEEPSEEK_API_KEY=你的新 Key
```

然后在当前 Shell 中加载并运行：

```bash
set -a
source .env
set +a
```

`.env` 已被 `.gitignore` 忽略，但仍应使用最小权限保存，并在 Key 泄露后立即撤销和轮换。

## 运行测试

运行 Harness 的完整测试套件：

```bash
python -m pytest
```

当前经过验证的结果是 `55 passed`。

## 运行真实 Demo

演示项目包含一个故意实现错误的 `add` 函数。为保留模板，先把它复制到临时目录，并为 Git Diff 建立基线：

```bash
demo_dir="$(mktemp -d /tmp/coding-agent-demo.XXXXXX)"
cp sandbox_projects/bug_project_1/calculator.py "$demo_dir/calculator.py"
cp sandbox_projects/bug_project_1/test_calculator.py "$demo_dir/test_calculator.py"
cp sandbox_projects/bug_project_1/pytest.ini "$demo_dir/pytest.ini"
git -C "$demo_dir" init
git -C "$demo_dir" add calculator.py test_calculator.py pytest.ini
```

从 Harness 项目根目录运行：

```bash
python main.py \
  --project-root "$demo_dir" \
  --max-repair-attempts 3 \
  "修复 calculator.py 中 add 函数的实现错误，不允许修改测试"
```

成功时 CLI 返回退出码 `0`；测试最终仍失败时返回 `1`。标准输出先显示每个 Node 的 JSON Trace，最后显示 Markdown 报告。

真实 Demo 已验证以下闭环：首次 pytest 失败，Agent 修改且仅修改 `calculator.py`，第二次 pytest 通过，最终报告包含真实 Git Diff。

## 安全边界与已知范围

这是教学用 Mini Harness，不是可直接托管不可信仓库的生产沙箱。当前范围是：

- 只处理 Python 项目
- 只搜索 Python 文件
- 只允许修改已有 `.py` 文件
- 只允许运行 pytest
- 模型服务异常会直接暴露，不进行 SDK 隐式重试
- 没有 Docker、操作系统级隔离、数据库或长期记忆
- 不提供自动回滚；应在独立 Git 工作区或临时副本中运行

这些限制让权限模型保持简单、明确、可测试。

## 测试策略

- Guardrail 测试：正常路径、路径逃逸、符号链接、非法命令和非法扩展名
- Tool 测试：读、写、搜索、命令执行和 Git Diff
- Node 测试：输入契约、部分 State 更新和模型输出解析
- Graph 测试：初始成功、失败修复、条件路由和重试上限
- CLI 测试：参数、初始 State、退出码和报告输出
- Sandbox Fixture：确认演示项目在修复前确实失败
- Workflow Smoke Test：验证最小工作流能够串联执行

## 面试讲解

### 为什么 Coding Agent 比普通 Chatbot 更体现 Harness 工程能力？

普通 Chatbot 的核心输出通常是文本。Coding Agent 会读取文件、执行命令并修改磁盘，具有真实副作用，因此必须解决权限、状态一致性、失败恢复、可观测性和事实验证问题。模型只是一个非确定性组件，Harness 才负责把它约束成可执行、可终止、可审计的系统。

### 为什么 Node 不应该随便修改所有 State 字段？

如果每个 Node 都能重写整个 State，一个节点的改动可能悄悄破坏其他节点依赖的数据。部分更新让字段所有权清晰：哪个节点写了什么可以被独立测试，流程错误也更容易定位。

### Tool 和 Node 有什么区别？

Node 表达业务步骤并参与流程编排；Tool 封装单个动作。Tester Node 决定何时运行测试并把结果写入 State，而 `run_command` Tool 只负责在 Guardrail 通过后执行允许的命令。

### 为什么不能只靠提示词限制权限？

提示词属于模型上下文，模型输出并不可靠。Path、Command 和 Edit Guard 使用普通 Python 代码在副作用发生前做确定性验证，这才是真正可测试的权限边界。

### 为什么 Verifier 不能相信模型？

模型只能根据文本推测修改是否正确，pytest 才能提供可重复的外部证据。因此 Verifier 读取测试退出码，而不是询问模型“是否修复成功”。

### 如何保证 Retry Loop 最终停止？

State 保存 `max_repair_attempts`，Graph 在每次验证失败后用已完成修复次数进行条件路由。达到上限后必须进入 Reporter，LangGraph 的 recursion limit 还提供额外的执行保护。

### Trace 有什么价值？

Agent 的结果可能受到模型、文件内容和命令输出共同影响。结构化 Trace 能还原节点顺序和关键状态摘要，使“模型偶尔失败”变成可以定位到具体步骤的问题。

## 最终验证记录

- Harness 自动化测试：55 项全部通过
- 真实 DeepSeek Demo：通过
- Demo 测试变化：首次失败，修复后 `1 passed`
- Demo 修改范围：仅 `calculator.py`
- 最终报告：包含验证状态、测试次数、修改计划和 Python Git Diff
