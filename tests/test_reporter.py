"""Reporter 测试：验证报告只依据 State 与真实 Git Diff 事实。"""

from copy import deepcopy
from pathlib import Path

import pytest

from agent.nodes.reporter import reporter_node


def test_reporter_generates_success_report(
    tmp_path: Path,
    state_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = state_factory(
        str(tmp_path),
        task="修复 add 函数",
        test_runs=[
            {"command": [], "exit_code": 1, "stdout": "failed", "stderr": ""},
            {"command": [], "exit_code": 0, "stdout": "passed", "stderr": ""},
        ],
        edit_plan=[
            {
                "path": "math_utils.py",
                "instruction": "将减法改为加法",
                "reason": "符合 add 语义",
            }
        ],
        edited_files=["math_utils.py"],
        verification_passed=True,
    )
    original = deepcopy(state)
    diff = "diff --git a/math_utils.py b/math_utils.py\n-return a - b\n+return a + b\n"
    monkeypatch.setattr("agent.nodes.reporter.get_git_diff", lambda _: diff)
    monkeypatch.setattr("agent.nodes.reporter.log_trace", lambda **_: None)

    report = reporter_node(state)["final_report"]

    assert "成功（测试通过）" in report
    assert "测试执行次数：2" in report
    assert "最新测试退出码：0" in report
    assert "`math_utils.py`" in report
    assert "将减法改为加法" in report
    assert diff.rstrip() in report
    assert state == original


def test_reporter_generates_truthful_failure_report(
    tmp_path: Path,
    state_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = state_factory(
        str(tmp_path),
        test_runs=[
            {"command": [], "exit_code": 1, "stdout": "failed", "stderr": ""}
        ],
        verification_passed=False,
    )
    monkeypatch.setattr("agent.nodes.reporter.get_git_diff", lambda _: "")
    monkeypatch.setattr("agent.nodes.reporter.log_trace", lambda **_: None)

    report = reporter_node(state)["final_report"]

    assert "失败（测试未通过）" in report
    assert "最新测试退出码：1" in report
    assert "- 无" in report
    assert "（无 Python 文件差异）" in report


@pytest.mark.parametrize(
    "test_runs, verification_passed",
    [([], True), ([{"command": [], "exit_code": 0, "stdout": "", "stderr": ""}], None)],
)
def test_reporter_rejects_missing_verification_evidence(
    tmp_path: Path,
    state_factory,
    test_runs,
    verification_passed,
) -> None:
    state = state_factory(
        str(tmp_path),
        test_runs=test_runs,
        verification_passed=verification_passed,
    )

    with pytest.raises(ValueError):
        reporter_node(state)


def test_reporter_propagates_git_diff_failure(
    tmp_path: Path,
    state_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = state_factory(
        str(tmp_path),
        test_runs=[{"command": [], "exit_code": 0, "stdout": "", "stderr": ""}],
        verification_passed=True,
    )

    def fail_git_diff(_):
        raise RuntimeError("git diff failed")

    monkeypatch.setattr("agent.nodes.reporter.get_git_diff", fail_git_diff)
    monkeypatch.setattr("agent.nodes.reporter.log_trace", lambda **_: None)

    with pytest.raises(RuntimeError, match="git diff failed"):
        reporter_node(state)
