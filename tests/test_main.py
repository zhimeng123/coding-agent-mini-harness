"""CLI 入口测试：验证参数、初始 State 和 Graph 调用边界。"""

import sys
from pathlib import Path

import pytest

import main as main_module


def test_build_initial_state_populates_complete_contract(tmp_path: Path) -> None:
    state = main_module.build_initial_state(
        task="  修复测试失败  ",
        project_root=tmp_path,
        max_repair_attempts=2,
    )

    assert state == {
        "task": "修复测试失败",
        "project_root": str(tmp_path.resolve()),
        "test_command": [sys.executable, "-m", "pytest"],
        "max_repair_attempts": 2,
        "test_runs": [],
        "analysis": "",
        "search_queries": [],
        "related_files": [],
        "code_context": [],
        "edit_plan": [],
        "proposed_edits": [],
        "edited_files": [],
        "verification_passed": None,
        "final_report": "",
    }


@pytest.mark.parametrize(
    "task, max_attempts, expected_exception",
    [
        ("   ", 1, ValueError),
        ("fix", 0, ValueError),
        ("fix", True, TypeError),
    ],
)
def test_build_initial_state_rejects_invalid_input(
    tmp_path: Path,
    task: str,
    max_attempts,
    expected_exception: type[Exception],
) -> None:
    with pytest.raises(expected_exception):
        main_module.build_initial_state(task, tmp_path, max_attempts)


def test_main_invokes_graph_and_prints_success_report(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture,
) -> None:
    captured = {}

    class FakeGraph:
        def invoke(self, state, config):
            captured["state"] = state
            captured["config"] = config
            return {
                **state,
                "verification_passed": True,
                "final_report": "demo success",
            }

    monkeypatch.setattr(main_module, "build_graph", lambda: FakeGraph())

    exit_code = main_module.main(
        [
            "--project-root",
            str(tmp_path),
            "--max-repair-attempts",
            "2",
            "修复 add 函数",
        ]
    )

    assert exit_code == 0
    assert capsys.readouterr().out == "demo success\n"
    assert captured["state"]["task"] == "修复 add 函数"
    assert captured["state"]["max_repair_attempts"] == 2
    assert captured["config"] == {"recursion_limit": 30}


def test_main_returns_nonzero_when_verification_fails(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture,
) -> None:
    class FakeGraph:
        def invoke(self, state, config):
            return {
                **state,
                "verification_passed": False,
                "final_report": "demo failed",
            }

    monkeypatch.setattr(main_module, "build_graph", lambda: FakeGraph())

    exit_code = main_module.main(
        ["--project-root", str(tmp_path), "修复失败"],
    )

    assert exit_code == 1
    assert capsys.readouterr().out == "demo failed\n"
