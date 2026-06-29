"""Guardrail 测试：证明路径、命令和编辑类型边界不可绕过。"""

import sys
from pathlib import Path

import pytest

from agent.guardrails.command_guard import validate_test_command
from agent.guardrails.edit_guard import validate_edit_path
from agent.guardrails.path_guard import resolve_safe_path


def test_path_guard_accepts_nested_relative_path(tmp_path: Path) -> None:
    project = tmp_path / "project"
    target = project / "src" / "app.py"
    target.parent.mkdir(parents=True)
    target.write_text("value = 1\n", encoding="utf-8")

    assert resolve_safe_path(project, "src/app.py") == target.resolve()


@pytest.mark.parametrize("requested", ["../outside.py", "/tmp/outside.py"])
def test_path_guard_rejects_escaping_paths(
    tmp_path: Path,
    requested: str,
) -> None:
    project = tmp_path / "project"
    project.mkdir()

    with pytest.raises(PermissionError):
        resolve_safe_path(project, requested)


def test_path_guard_rejects_external_symlink(tmp_path: Path) -> None:
    project = tmp_path / "project"
    project.mkdir()
    outside = tmp_path / "outside.py"
    outside.write_text("secret = True\n", encoding="utf-8")
    (project / "escape.py").symlink_to(outside)

    with pytest.raises(PermissionError):
        resolve_safe_path(project, "escape.py")


def test_command_guard_allows_only_exact_pytest_command() -> None:
    validate_test_command([sys.executable, "-m", "pytest"])

    denied_commands = [
        ["pytest"],
        [sys.executable, "-c", "print('unsafe')"],
        [sys.executable, "-m", "pytest", "-q"],
        ["sh", "-c", "pytest"],
    ]
    for command in denied_commands:
        with pytest.raises(PermissionError):
            validate_test_command(command)


@pytest.mark.parametrize("path", ["README.md", ".env", "Makefile", "app.PY"])
def test_edit_guard_rejects_non_python_suffixes(path: str) -> None:
    with pytest.raises(PermissionError):
        validate_edit_path(Path(path))


def test_edit_guard_accepts_lowercase_python_suffix() -> None:
    validate_edit_path(Path("src/app.py"))
