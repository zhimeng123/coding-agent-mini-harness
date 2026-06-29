"""只读 Git Diff Tool：获取 sandbox 项目中的 Python 代码差异。"""

import subprocess
from pathlib import Path

from agent.guardrails.path_guard import resolve_safe_path


GIT_DIFF_TIMEOUT_SECONDS = 10

# 命令参数完全由 Harness 固定，模型不能添加其他 Git 子命令或参数。
# --no-pager：禁止 Git 启动分页器。
# --no-ext-diff：禁止仓库配置调用外部 diff 程序。
# --no-textconv：禁止通过 textconv 过滤器执行外部转换程序。
# --no-color：保证返回稳定、适合报告和测试的纯文本。
# :(glob)**/*.py：由 Git pathspec 负责匹配所有层级的 Python 文件。
GIT_DIFF_COMMAND = [
    "git",
    "--no-pager",
    "diff",
    "--no-ext-diff",
    "--no-textconv",
    "--no-color",
    "--",
    ":(glob)**/*.py",
]


def get_git_diff(project_root: str | Path) -> str:
    """返回项目中未暂存 Python 文件修改的 Git Diff 文本。

    项目不是 Git 仓库、Git 命令失败或执行超时时，底层异常会直接向上
    传播。Tool 不执行初始化、暂存、提交或任何形式的工作区修改。
    """
    # 复用 Path Guard 对项目根目录进行规范化，并确认它真实存在且是目录。
    root = resolve_safe_path(project_root, ".")

    result = subprocess.run(
        # 传入副本，避免 subprocess 或测试替身持有模块级可变列表。
        GIT_DIFF_COMMAND.copy(),
        cwd=root,
        shell=False,
        capture_output=True,
        text=True,
        timeout=GIT_DIFF_TIMEOUT_SECONDS,
        # Git 返回非零退出码时抛出 CalledProcessError，不能把错误文本当 Diff。
        check=True,
    )

    return result.stdout
