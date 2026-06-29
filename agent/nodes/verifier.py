"""Verifier 节点：根据最新测试退出码生成确定性的验证结论。"""

from agent.state import AgentState
from agent.traces.trace_logger import log_trace


def verifier_node(state: AgentState) -> dict[str, bool]:
    """读取最新测试结果，并返回 ``verification_passed`` 部分更新。"""
    # Verifier 必须建立在 Tester 的真实执行结果之上。没有测试记录时，
    # 任何“是否修复”的结论都没有外部证据，因此直接暴露流程顺序错误。
    if not state["test_runs"]:
        raise ValueError("Verifier requires at least one test result")

    latest_test = state["test_runs"][-1]

    log_trace(
        node="verifier",
        event="started",
        details={"test_exit_code": latest_test["exit_code"]},
    )

    # pytest 以退出码 0 表示测试通过；任何非零退出码都必须视为未通过。
    # Verifier 不读取模型分析，也不会让模型替代这个确定性判断。
    verification_passed = latest_test["exit_code"] == 0

    log_trace(
        node="verifier",
        event="completed",
        details={"verification_passed": verification_passed},
    )

    # 条件边稍后会读取这个字段决定进入报告还是重试。Verifier 本身不路由。
    return {"verification_passed": verification_passed}
