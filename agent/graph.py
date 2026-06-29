"""Coding Agent 的 LangGraph 工作流。"""

from typing import Literal

from langgraph.graph import END, START, StateGraph

from agent.nodes.analyzer import analyzer_node
from agent.nodes.apply_edits import apply_edits_node
from agent.nodes.context_loader import context_loader_node
from agent.nodes.editor import editor_node
from agent.nodes.planner import planner_node
from agent.nodes.reporter import reporter_node
from agent.nodes.searcher import searcher_node
from agent.nodes.tester import tester_node
from agent.nodes.verifier import verifier_node
from agent.state import AgentState


def route_after_initial_test(
    state: AgentState,
) -> Literal["analyzer", "verifier"]:
    """根据初始测试退出码决定是否进入修复流程。"""
    # 路由必须建立在 Tester 的真实结果上；没有测试记录说明图执行顺序错误。
    if not state["test_runs"]:
        raise ValueError("Initial test routing requires at least one test result")

    latest_test = state["test_runs"][-1]
    if latest_test["exit_code"] == 0:
        return "verifier"
    return "analyzer"


def route_after_verification(
    state: AgentState,
) -> Literal["analyzer", "reporter"]:
    """测试通过时结束；失败时按修复次数决定重试或报告。"""
    if not isinstance(state["verification_passed"], bool):
        raise ValueError("Verification routing requires a boolean result")

    if not state["test_runs"]:
        raise ValueError("Verification routing requires at least one test result")

    max_attempts = state["max_repair_attempts"]
    if isinstance(max_attempts, bool) or not isinstance(max_attempts, int):
        raise TypeError("max_repair_attempts must be an integer")
    if max_attempts < 1:
        raise ValueError("max_repair_attempts must be at least one")

    if state["verification_passed"]:
        return "reporter"

    # 第一条 test_runs 是初始测试；后续每条都代表一次修复后的验证测试。
    completed_repair_attempts = len(state["test_runs"]) - 1
    if completed_repair_attempts < max_attempts:
        return "analyzer"
    return "reporter"


def build_graph():
    """构建并编译带初始测试条件路由的工作流。"""
    builder = StateGraph(AgentState)

    builder.add_node("initial_tester", tester_node)
    builder.add_node("analyzer", analyzer_node)
    builder.add_node("searcher", searcher_node)
    builder.add_node("context_loader", context_loader_node)
    builder.add_node("planner", planner_node)
    builder.add_node("editor", editor_node)
    builder.add_node("apply_edits", apply_edits_node)
    builder.add_node("verification_tester", tester_node)
    builder.add_node("verifier", verifier_node)
    builder.add_node("reporter", reporter_node)

    builder.add_edge(START, "initial_tester")
    builder.add_edge("analyzer", "searcher")
    builder.add_edge("searcher", "context_loader")
    builder.add_edge("context_loader", "planner")
    builder.add_edge("planner", "editor")
    builder.add_edge("editor", "apply_edits")
    builder.add_edge("apply_edits", "verification_tester")
    builder.add_edge("verification_tester", "verifier")
    builder.add_edge("reporter", END)

    # 初始测试通过时跳过全部模型和编辑节点；失败时才进入 Analyzer。
    builder.add_conditional_edges(
        "initial_tester",
        route_after_initial_test,
    )

    # 验证失败只在剩余修复次数充足时回到 Analyzer，避免无上限循环。
    builder.add_conditional_edges(
        "verifier",
        route_after_verification,
    )

    return builder.compile()
