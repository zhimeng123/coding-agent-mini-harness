from agent.state import AgentState, TestResult
from agent.traces.trace_logger import log_trace
from agent.tools.run_command import run_command

def tester_node(state: AgentState) -> dict[str, list[TestResult]]:
    # 执行State中指定的测试命令，返回“test_runs”的部分更新
    log_trace(
        node="tester",
        event="started",
        details={"existing_test_runs": len(state["test_runs"])},
    )

    # Node 不直接操作 subprocess. 命令权限检测、工作目录安全检测、进程执行 均由 run_command Tools 统一负责
    result = run_command(
        project_root=state["project_root"],
        command=state["test_command"],
    )

    log_trace(
        node="tester",
        event="completed",
        details={"exit_code":result["exit_code"]},
    )

    updated_test_runs = [*state["test_runs"], result]
    return {"test_runs": updated_test_runs}
