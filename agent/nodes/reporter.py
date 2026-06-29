"""Reporter 节点：将 State 与 Git Diff 汇总成确定性的最终报告。"""

from agent.state import AgentState
from agent.tools.git_diff import get_git_diff
from agent.traces.trace_logger import log_trace


def reporter_node(state: AgentState) -> dict[str, str]:
    """生成最终 Markdown 报告，并返回 ``final_report`` 部分更新。"""
    # Reporter 不能猜测最终状态。只有 Verifier 写入明确布尔值后，报告才
    # 拥有“成功”或“失败”的外部测试依据。
    if not isinstance(state["verification_passed"], bool):
        raise ValueError("Reporter requires a boolean verification result")

    if not state["test_runs"]:
        raise ValueError("Reporter requires at least one test result")

    latest_test = state["test_runs"][-1]
    verification_passed = state["verification_passed"]

    log_trace(
        node="reporter",
        event="started",
        details={"verification_passed": verification_passed},
    )

    # Diff 是磁盘和 Git 基线之间的真实差异。Git 失败时异常直接向上传递，
    # Reporter 不使用模型描述或 State 中的计划伪造修改证据。
    git_diff = get_git_diff(state["project_root"])

    status = "成功（测试通过）" if verification_passed else "失败（测试未通过）"

    if state["edited_files"]:
        edited_files_section = "\n".join(
            f"- `{path}`"
            for path in state["edited_files"]
        )
    else:
        edited_files_section = "- 无"

    if state["edit_plan"]:
        edit_plan_section = "\n".join(
            (
                f"{index}. `{step['path']}`\n"
                f"   - 修改：{step['instruction']}\n"
                f"   - 原因：{step['reason']}"
            )
            for index, step in enumerate(state["edit_plan"], start=1)
        )
    else:
        edit_plan_section = "无"

    # 空 Diff 是一种真实结果，必须明确展示，不能省略后让读者误以为报告
    # 丢失了这一部分证据。
    diff_section = git_diff.rstrip() if git_diff else "（无 Python 文件差异）"

    final_report = f"""# Coding Agent 执行报告

## 最终状态

{status}

## 用户任务

{state["task"]}

## 测试证据

- 测试执行次数：{len(state["test_runs"])}
- 最新测试退出码：{latest_test["exit_code"]}

## 修改文件

{edited_files_section}

## 修改计划

{edit_plan_section}

## Python Git Diff

```diff
{diff_section}
```
"""

    log_trace(
        node="reporter",
        event="completed",
        details={"report_length": len(final_report)},
    )

    return {"final_report": final_report}
