"""Sandbox 模板测试：证明真实 pytest 能稳定复现预期 bug。"""

import shutil
import sys
from pathlib import Path

from agent.tools.run_command import run_command


def test_bug_project_template_has_one_known_failure(tmp_path: Path) -> None:
    """复制模板后运行真实 pytest，避免测试缓存污染源模板。"""
    repository_root = Path(__file__).resolve().parents[1]
    template = repository_root / "sandbox_projects" / "bug_project_1"
    project = tmp_path / "bug_project_1"
    shutil.copytree(template, project)

    result = run_command(
        project_root=project,
        command=[sys.executable, "-m", "pytest"],
    )

    assert result["exit_code"] == 1
    assert "test_add_returns_sum" in result["stdout"]
    assert "assert -1 == 5" in result["stdout"]
    assert "1 failed" in result["stdout"]
