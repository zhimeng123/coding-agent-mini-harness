import subprocess
from pathlib import Path
from agent.guardrails.command_guard import validate_test_command
from agent.guardrails.path_guard import resolve_safe_path
from agent.state import TestResult

def run_command(
    project_root: str | Path,
    command: list[str],
) -> TestResult:
    validate_test_command(command)
    root = resolve_safe_path(project_root, ".")
    safe_command = command.copy()

    shell_result = subprocess.run(
        safe_command,
        cwd=root,
        shell=False,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )

    return TestResult(
        command=safe_command,
        exit_code=shell_result.returncode,
        stdout=shell_result.stdout,
        stderr=shell_result.stderr,
    )
