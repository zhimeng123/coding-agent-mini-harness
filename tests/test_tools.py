"""Tool 测试：验证真实临时文件 I/O 和受控进程调用契约。"""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from agent.tools.read_file import read_file
from agent.tools.run_command import run_command
from agent.tools.search_code import search_code
from agent.tools.write_file import write_file
from agent.traces.trace_logger import log_trace


def test_read_file_reads_utf8_and_rejects_escape(tmp_path: Path) -> None:
    project = tmp_path / "project"
    project.mkdir()
    source = project / "app.py"
    source.write_text("消息 = '你好'\n", encoding="utf-8")

    assert read_file(str(project), "app.py") == "消息 = '你好'\n"
    with pytest.raises(PermissionError):
        read_file(str(project), "../outside.py")


def test_search_code_returns_unique_sorted_python_paths(tmp_path: Path) -> None:
    project = tmp_path / "project"
    (project / "src").mkdir(parents=True)
    (project / "z.py").write_text("needle\n", encoding="utf-8")
    (project / "src" / "a.py").write_text("needle needle\n", encoding="utf-8")
    (project / "src" / "ignored.txt").write_text("needle\n", encoding="utf-8")

    assert search_code(str(project), "needle") == ["src/a.py", "z.py"]


def test_write_file_writes_python_but_does_not_create_missing_file(
    tmp_path: Path,
) -> None:
    project = tmp_path / "project"
    project.mkdir()
    source = project / "app.py"
    source.write_text("old\n", encoding="utf-8")

    write_file(project, "app.py", "new\n")
    assert source.read_text(encoding="utf-8") == "new\n"

    with pytest.raises(FileNotFoundError):
        write_file(project, "missing.py", "created\n")
    assert not (project / "missing.py").exists()


def test_write_file_rejects_non_python_without_modifying_it(tmp_path: Path) -> None:
    project = tmp_path / "project"
    project.mkdir()
    readme = project / "README.md"
    readme.write_text("original\n", encoding="utf-8")

    with pytest.raises(PermissionError):
        write_file(project, "README.md", "changed\n")
    assert readme.read_text(encoding="utf-8") == "original\n"


def test_run_command_uses_safe_subprocess_arguments(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured = {}
    command = [sys.executable, "-m", "pytest"]

    def fake_run(received_command, **kwargs):
        captured["command"] = received_command
        captured["kwargs"] = kwargs
        return subprocess.CompletedProcess(
            received_command,
            returncode=1,
            stdout="failed",
            stderr="AssertionError",
        )

    monkeypatch.setattr("agent.tools.run_command.subprocess.run", fake_run)
    result = run_command(tmp_path, command)

    assert result["exit_code"] == 1
    assert result["command"] == command
    assert result["command"] is not command
    assert captured["command"] is not command
    assert captured["kwargs"] == {
        "cwd": tmp_path.resolve(),
        "shell": False,
        "capture_output": True,
        "text": True,
        "timeout": 30,
        "check": False,
    }


def test_trace_logger_outputs_one_json_line(capsys: pytest.CaptureFixture) -> None:
    log_trace("tester", "started", {"message": "开始测试"})

    output = capsys.readouterr().out
    record = json.loads(output)
    assert output.count("\n") == 1
    assert record["node"] == "tester"
    assert record["event"] == "started"
    assert record["details"] == {"message": "开始测试"}
    assert record["timestamp"].endswith("+00:00")
