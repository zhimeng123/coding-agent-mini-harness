"""Node 测试：验证部分 State 更新、模型输出契约和副作用边界。"""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from agent.nodes.analyzer import analyzer_node
from agent.nodes.apply_edits import apply_edits_node
from agent.nodes.context_loader import context_loader_node
from agent.nodes.editor import editor_node
from agent.nodes.planner import planner_node
from agent.nodes.searcher import searcher_node
from agent.nodes.tester import tester_node as run_tester_node
from agent.nodes.verifier import verifier_node


def test_tester_appends_result_without_mutating_state(
    tmp_path: Path,
    state_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    previous = {"command": [], "exit_code": 1, "stdout": "old", "stderr": ""}
    new_result = {"command": [], "exit_code": 0, "stdout": "passed", "stderr": ""}
    state = state_factory(str(tmp_path), test_runs=[previous])
    original = deepcopy(state)
    monkeypatch.setattr("agent.nodes.tester.run_command", lambda **_: new_result)
    monkeypatch.setattr("agent.nodes.tester.log_trace", lambda **_: None)

    assert run_tester_node(state) == {"test_runs": [previous, new_result]}
    assert state == original


def test_analyzer_returns_structured_fields(
    tmp_path: Path,
    state_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    failed = {"command": [], "exit_code": 1, "stdout": "FAILED", "stderr": "error"}
    payload = {"analysis": "测试事实与原因假设", "search_queries": ["target"]}
    state = state_factory(str(tmp_path), test_runs=[failed])
    monkeypatch.setattr(
        "agent.nodes.analyzer.chat_with_deepseek",
        lambda **_: json.dumps(payload, ensure_ascii=False),
    )
    monkeypatch.setattr("agent.nodes.analyzer.log_trace", lambda **_: None)

    assert analyzer_node(state) == payload


def test_searcher_and_context_loader_use_tools(
    tmp_path: Path,
    state_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = state_factory(str(tmp_path), search_queries=["a", "b"])
    monkeypatch.setattr(
        "agent.nodes.searcher.search_code",
        lambda project_root, query: ["b.py", "a.py"] if query == "a" else ["a.py"],
    )
    monkeypatch.setattr("agent.nodes.searcher.log_trace", lambda **_: None)
    search_update = searcher_node(state)
    assert search_update == {"related_files": ["a.py", "b.py"]}

    state.update(search_update)
    monkeypatch.setattr(
        "agent.nodes.context_loader.read_file",
        lambda project_root, requested_path: f"content:{requested_path}",
    )
    monkeypatch.setattr("agent.nodes.context_loader.log_trace", lambda **_: None)
    assert context_loader_node(state) == {
        "code_context": [
            {"path": "a.py", "content": "content:a.py"},
            {"path": "b.py", "content": "content:b.py"},
        ]
    }


def test_planner_preserves_multiple_valid_steps(
    tmp_path: Path,
    state_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    plan = [
        {"path": "a.py", "instruction": "change a", "reason": "fix a"},
        {"path": "b.py", "instruction": "change b", "reason": "fix b"},
    ]
    state = state_factory(
        str(tmp_path),
        analysis="root cause",
        code_context=[
            {"path": "a.py", "content": "a = 1\n"},
            {"path": "b.py", "content": "b = 2\n"},
        ],
    )
    monkeypatch.setattr(
        "agent.nodes.planner.chat_with_deepseek",
        lambda **_: json.dumps({"edit_plan": plan}),
    )
    monkeypatch.setattr("agent.nodes.planner.log_trace", lambda **_: None)

    assert planner_node(state) == {"edit_plan": plan}


def test_editor_reorders_candidates_to_plan_order(
    tmp_path: Path,
    state_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = state_factory(
        str(tmp_path),
        analysis="root cause",
        code_context=[
            {"path": "a.py", "content": "a = 1\n"},
            {"path": "b.py", "content": "b = 2\n"},
        ],
        edit_plan=[
            {"path": "a.py", "instruction": "change a", "reason": "fix"},
            {"path": "b.py", "instruction": "change b", "reason": "fix"},
        ],
    )
    response = {
        "proposed_edits": [
            {"path": "b.py", "content": "b = 20\n"},
            {"path": "a.py", "content": "a = 10\n"},
        ]
    }
    monkeypatch.setattr(
        "agent.nodes.editor.chat_with_deepseek",
        lambda **_: json.dumps(response),
    )
    monkeypatch.setattr("agent.nodes.editor.log_trace", lambda **_: None)

    assert editor_node(state) == {
        "proposed_edits": [
            {"path": "a.py", "content": "a = 10\n"},
            {"path": "b.py", "content": "b = 20\n"},
        ]
    }


def test_apply_edits_preflight_prevents_partial_write(
    tmp_path: Path,
    state_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "a.py"
    readme = tmp_path / "README.md"
    source.write_text("a = 1\n", encoding="utf-8")
    readme.write_text("original\n", encoding="utf-8")
    state = state_factory(
        str(tmp_path),
        related_files=["a.py", "README.md"],
        code_context=[
            {"path": "a.py", "content": "a = 1\n"},
            {"path": "README.md", "content": "original\n"},
        ],
        edit_plan=[
            {"path": "a.py", "instruction": "change", "reason": "fix"},
            {"path": "README.md", "instruction": "change", "reason": "fix"},
        ],
        proposed_edits=[
            {"path": "a.py", "content": "a = 10\n"},
            {"path": "README.md", "content": "changed\n"},
        ],
    )
    monkeypatch.setattr("agent.nodes.apply_edits.log_trace", lambda **_: None)

    with pytest.raises(PermissionError):
        apply_edits_node(state)
    assert source.read_text(encoding="utf-8") == "a = 1\n"
    assert readme.read_text(encoding="utf-8") == "original\n"


def test_apply_edits_accumulates_files_across_retries(
    tmp_path: Path,
    state_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "current.py"
    source.write_text("value = 1\n", encoding="utf-8")
    state = state_factory(
        str(tmp_path),
        code_context=[{"path": "current.py", "content": "value = 1\n"}],
        edit_plan=[
            {"path": "current.py", "instruction": "change", "reason": "fix"}
        ],
        proposed_edits=[{"path": "current.py", "content": "value = 2\n"}],
        edited_files=["previous.py"],
    )
    monkeypatch.setattr("agent.nodes.apply_edits.log_trace", lambda **_: None)

    update = apply_edits_node(state)

    assert update == {"edited_files": ["previous.py", "current.py"]}
    assert source.read_text(encoding="utf-8") == "value = 2\n"


@pytest.mark.parametrize("exit_code, expected", [(0, True), (1, False), (2, False)])
def test_verifier_uses_latest_exit_code(
    tmp_path: Path,
    state_factory,
    monkeypatch: pytest.MonkeyPatch,
    exit_code: int,
    expected: bool,
) -> None:
    state = state_factory(
        str(tmp_path),
        test_runs=[{"command": [], "exit_code": exit_code, "stdout": "", "stderr": ""}],
    )
    monkeypatch.setattr("agent.nodes.verifier.log_trace", lambda **_: None)

    assert verifier_node(state) == {"verification_passed": expected}
