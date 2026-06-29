"""Coding Agent Mini Harness 的命令行入口。"""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from agent.graph import build_graph
from agent.state import AgentState


def positive_integer(value: str) -> int:
    """把 CLI 文本转换成至少为 1 的整数。"""
    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be an integer") from exc

    if parsed < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return parsed


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """解析用户任务、sandbox 项目路径和最大修复次数。"""
    parser = argparse.ArgumentParser(
        description="Run the Coding Agent Mini Harness on a Python project.",
    )
    parser.add_argument(
        "task",
        help="The code repair task for the agent.",
    )
    parser.add_argument(
        "--project-root",
        required=True,
        type=Path,
        help="Path to the sandbox Python project.",
    )
    parser.add_argument(
        "--max-repair-attempts",
        type=positive_integer,
        default=3,
        help="Maximum number of analyze-edit-verify cycles (default: 3).",
    )
    return parser.parse_args(argv)


def build_initial_state(
    task: str,
    project_root: str | Path,
    max_repair_attempts: int,
) -> AgentState:
    """根据 CLI 输入创建满足 AgentState 契约的完整初始状态。"""
    normalized_task = task.strip()
    if not normalized_task:
        raise ValueError("task must be a non-empty string")

    if isinstance(max_repair_attempts, bool) or not isinstance(
        max_repair_attempts,
        int,
    ):
        raise TypeError("max_repair_attempts must be an integer")
    if max_repair_attempts < 1:
        raise ValueError("max_repair_attempts must be at least one")

    # project_root 是 Harness 配置的信任边界。入口处将其解析成真实绝对目录，
    # 后续所有文件 Tool 再通过各自的 Path Guard 验证相对路径。
    root = Path(project_root).expanduser().resolve(strict=True)
    if not root.is_dir():
        raise NotADirectoryError(f"Project root is not a directory: {root}")

    return AgentState(
        task=normalized_task,
        project_root=str(root),
        test_command=[sys.executable, "-m", "pytest"],
        max_repair_attempts=max_repair_attempts,
        test_runs=[],
        analysis="",
        search_queries=[],
        related_files=[],
        code_context=[],
        edit_plan=[],
        proposed_edits=[],
        edited_files=[],
        verification_passed=None,
        final_report="",
    )


def main(argv: Sequence[str] | None = None) -> int:
    """运行完整 Graph、打印最终报告，并返回适合 Shell 的退出码。"""
    args = parse_args(argv)
    initial_state = build_initial_state(
        task=args.task,
        project_root=args.project_root,
        max_repair_attempts=args.max_repair_attempts,
    )

    graph = build_graph()

    # 一轮修复包含多个顺序 Node。递归限制需要随业务上限增长，同时仍由
    # max_repair_attempts 保证业务循环最终停止。
    recursion_limit = 10 + (args.max_repair_attempts * 10)
    final_state = graph.invoke(
        initial_state,
        config={"recursion_limit": recursion_limit},
    )

    print(final_state["final_report"])
    return 0 if final_state["verification_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
