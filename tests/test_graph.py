"""LangGraph 测试：锁定节点、边以及初始测试条件路由。"""

import pytest
from langgraph.graph import END, START

import agent.graph as graph_module
from agent.graph import (
    build_graph,
    route_after_initial_test,
    route_after_verification,
)


def test_graph_contains_exact_expected_nodes() -> None:
    """编译图，并确认没有遗漏或意外增加业务节点。"""
    graph = build_graph().get_graph()

    expected_nodes = {
        START,
        "initial_tester",
        "analyzer",
        "searcher",
        "context_loader",
        "planner",
        "editor",
        "apply_edits",
        "verification_tester",
        "verifier",
        "reporter",
        END,
    }

    assert set(graph.nodes) == expected_nodes


def test_graph_contains_exact_expected_edges() -> None:
    """确认固定流程与条件分支都存在，并且没有额外边。"""
    graph = build_graph().get_graph()
    actual_edges = {
        (edge.source, edge.target)
        for edge in graph.edges
    }

    expected_edges = {
        (START, "initial_tester"),
        ("initial_tester", "analyzer"),
        ("initial_tester", "verifier"),
        ("analyzer", "searcher"),
        ("searcher", "context_loader"),
        ("context_loader", "planner"),
        ("planner", "editor"),
        ("editor", "apply_edits"),
        ("apply_edits", "verification_tester"),
        ("verification_tester", "verifier"),
        ("verifier", "analyzer"),
        ("verifier", "reporter"),
        ("reporter", END),
    }

    assert actual_edges == expected_edges


@pytest.mark.parametrize(
    "exit_code, expected_node",
    [(0, "verifier"), (1, "analyzer"), (2, "analyzer")],
)
def test_initial_test_router_uses_latest_exit_code(
    state_factory,
    exit_code: int,
    expected_node: str,
) -> None:
    state = state_factory(
        "/sandbox/project",
        test_runs=[
            {"command": [], "exit_code": 1, "stdout": "old", "stderr": ""},
            {"command": [], "exit_code": exit_code, "stdout": "latest", "stderr": ""},
        ],
    )

    assert route_after_initial_test(state) == expected_node


def test_initial_test_router_rejects_missing_test_result(state_factory) -> None:
    state = state_factory("/sandbox/project", test_runs=[])

    with pytest.raises(ValueError):
        route_after_initial_test(state)


def test_verification_router_stops_immediately_after_success(state_factory) -> None:
    state = state_factory(
        "/sandbox/project",
        test_runs=[
            {"command": [], "exit_code": 1, "stdout": "initial", "stderr": ""},
            {"command": [], "exit_code": 0, "stdout": "passed", "stderr": ""},
        ],
        verification_passed=True,
        max_repair_attempts=3,
    )

    assert route_after_verification(state) == "reporter"


def test_verification_router_retries_before_limit(state_factory) -> None:
    state = state_factory(
        "/sandbox/project",
        test_runs=[
            {"command": [], "exit_code": 1, "stdout": "initial", "stderr": ""},
            {"command": [], "exit_code": 1, "stdout": "attempt 1", "stderr": ""},
        ],
        verification_passed=False,
        max_repair_attempts=3,
    )

    assert route_after_verification(state) == "analyzer"


def test_verification_router_stops_at_limit(state_factory) -> None:
    state = state_factory(
        "/sandbox/project",
        test_runs=[
            {"command": [], "exit_code": 1, "stdout": "initial", "stderr": ""},
            {"command": [], "exit_code": 1, "stdout": "attempt 1", "stderr": ""},
            {"command": [], "exit_code": 1, "stdout": "attempt 2", "stderr": ""},
            {"command": [], "exit_code": 1, "stdout": "attempt 3", "stderr": ""},
        ],
        verification_passed=False,
        max_repair_attempts=3,
    )

    assert route_after_verification(state) == "reporter"


@pytest.mark.parametrize("invalid_limit", [0, -1])
def test_verification_router_rejects_invalid_limit(
    state_factory,
    invalid_limit: int,
) -> None:
    state = state_factory(
        "/sandbox/project",
        test_runs=[{"command": [], "exit_code": 1, "stdout": "", "stderr": ""}],
        verification_passed=False,
        max_repair_attempts=invalid_limit,
    )

    with pytest.raises(ValueError):
        route_after_verification(state)


def test_passing_initial_test_skips_all_repair_nodes(
    state_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    def passing_tester(state):
        calls.append("initial_tester")
        return {
            "test_runs": [
                *state["test_runs"],
                {"command": [], "exit_code": 0, "stdout": "passed", "stderr": ""},
            ]
        }

    def forbidden_repair_node(state):
        raise AssertionError("repair node must not run when initial tests pass")

    def verifier(state):
        calls.append("verifier")
        return {"verification_passed": True}

    def reporter(state):
        calls.append("reporter")
        return {"final_report": "success"}

    monkeypatch.setattr(graph_module, "tester_node", passing_tester)
    for node_name in (
        "analyzer_node",
        "searcher_node",
        "context_loader_node",
        "planner_node",
        "editor_node",
        "apply_edits_node",
    ):
        monkeypatch.setattr(graph_module, node_name, forbidden_repair_node)
    monkeypatch.setattr(graph_module, "verifier_node", verifier)
    monkeypatch.setattr(graph_module, "reporter_node", reporter)

    state = state_factory("/sandbox/project")
    result = graph_module.build_graph().invoke(state)

    assert calls == ["initial_tester", "verifier", "reporter"]
    assert result["verification_passed"] is True
    assert result["final_report"] == "success"


def test_failed_repairs_stop_exactly_at_configured_limit(
    state_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = {"tester": 0, "analyzer": 0}

    def failing_tester(state):
        calls["tester"] += 1
        return {
            "test_runs": [
                *state["test_runs"],
                {"command": [], "exit_code": 1, "stdout": "failed", "stderr": ""},
            ]
        }

    def analyzer(state):
        calls["analyzer"] += 1
        return {"analysis": "hypothesis", "search_queries": ["target"]}

    monkeypatch.setattr(graph_module, "tester_node", failing_tester)
    monkeypatch.setattr(graph_module, "analyzer_node", analyzer)
    monkeypatch.setattr(
        graph_module,
        "searcher_node",
        lambda state: {"related_files": ["app.py"]},
    )
    monkeypatch.setattr(
        graph_module,
        "context_loader_node",
        lambda state: {"code_context": [{"path": "app.py", "content": "old"}]},
    )
    monkeypatch.setattr(
        graph_module,
        "planner_node",
        lambda state: {
            "edit_plan": [
                {"path": "app.py", "instruction": "change", "reason": "fix"}
            ]
        },
    )
    monkeypatch.setattr(
        graph_module,
        "editor_node",
        lambda state: {"proposed_edits": [{"path": "app.py", "content": "new"}]},
    )
    monkeypatch.setattr(
        graph_module,
        "apply_edits_node",
        lambda state: {"edited_files": ["app.py"]},
    )
    monkeypatch.setattr(
        graph_module,
        "verifier_node",
        lambda state: {"verification_passed": False},
    )
    monkeypatch.setattr(
        graph_module,
        "reporter_node",
        lambda state: {"final_report": "failed after limit"},
    )

    state = state_factory("/sandbox/project", max_repair_attempts=2)
    result = graph_module.build_graph().invoke(
        state,
        config={"recursion_limit": 100},
    )

    # 一次初始测试加两次修复后验证，因此 Tester 总共执行三次。
    assert calls == {"tester": 3, "analyzer": 2}
    assert len(result["test_runs"]) == 3
    assert result["verification_passed"] is False
    assert result["final_report"] == "failed after limit"
