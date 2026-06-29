"""Git Diff Tool 测试：验证只读命令和 Python pathspec。"""

import subprocess
from pathlib import Path

import pytest

from agent.tools.git_diff import (
    GIT_DIFF_COMMAND,
    GIT_DIFF_TIMEOUT_SECONDS,
    get_git_diff,
)


def run_git(project_root: Path, *arguments: str) -> None:
    """仅用于测试夹具：在临时目录中建立 Git 基线。"""
    subprocess.run(
        ["git", *arguments],
        cwd=project_root,
        shell=False,
        capture_output=True,
        text=True,
        check=True,
    )


def test_git_diff_returns_only_python_changes(tmp_path: Path) -> None:
    project = tmp_path / "project"
    nested = project / "src"
    nested.mkdir(parents=True)

    root_python = project / "app.py"
    nested_python = nested / "math_utils.py"
    readme = project / "README.md"
    root_python.write_text("value = 1\n", encoding="utf-8")
    nested_python.write_text("def add(a, b):\n    return a - b\n", encoding="utf-8")
    readme.write_text("original\n", encoding="utf-8")

    # 暂存初始文件只用于建立对比基线，不需要创建提交或配置 Git 用户。
    run_git(project, "init", "--quiet")
    run_git(project, "add", "app.py", "src/math_utils.py", "README.md")

    root_python.write_text("value = 2\n", encoding="utf-8")
    nested_python.write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    readme.write_text("changed\n", encoding="utf-8")

    diff = get_git_diff(project)

    assert "diff --git a/app.py b/app.py" in diff
    assert "diff --git a/src/math_utils.py b/src/math_utils.py" in diff
    assert "README.md" not in diff
    assert "return a - b" in diff
    assert "return a + b" in diff


def test_git_diff_rejects_non_git_directory(tmp_path: Path) -> None:
    with pytest.raises(subprocess.CalledProcessError):
        get_git_diff(tmp_path)


def test_git_diff_uses_fixed_safe_subprocess_arguments(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured = {}

    def fake_run(command, **kwargs):
        captured["command"] = command
        captured["kwargs"] = kwargs
        return subprocess.CompletedProcess(command, 0, stdout="diff text", stderr="")

    monkeypatch.setattr("agent.tools.git_diff.subprocess.run", fake_run)

    assert get_git_diff(tmp_path) == "diff text"
    assert captured["command"] == GIT_DIFF_COMMAND
    assert captured["command"] is not GIT_DIFF_COMMAND
    assert captured["kwargs"] == {
        "cwd": tmp_path.resolve(),
        "shell": False,
        "capture_output": True,
        "text": True,
        "timeout": GIT_DIFF_TIMEOUT_SECONDS,
        "check": True,
    }
