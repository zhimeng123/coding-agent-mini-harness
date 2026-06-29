"""安全写文件 Tool：覆写 sandbox 内已存在的 Python 文件。"""

from pathlib import Path

from agent.guardrails.edit_guard import validate_edit_path
from agent.guardrails.path_guard import resolve_safe_path


def resolve_writable_file(
    project_root: str | Path,
    requested_path: str | Path,
) -> Path:
    """解析并验证一个允许覆写的现有 Python 文件。"""
    # Path Guard 控制目标位置，拒绝绝对路径、目录穿越和外部符号链接。
    target_path = resolve_safe_path(project_root, requested_path)

    # 当前 MVP 只允许修改已经存在的文件，不能借写操作创建新路径。
    if not target_path.exists():
        raise FileNotFoundError(f"Edit target does not exist: {requested_path}")

    # 目录或其他非普通文件不能作为代码文件整体覆写。
    if not target_path.is_file():
        raise IsADirectoryError(
            f"Edit target is not a regular file: {requested_path}"
        )

    # Edit Guard 控制文件类型；当前白名单只包含严格小写的 .py。
    validate_edit_path(target_path)
    return target_path


def write_file(
    project_root: str | Path,
    requested_path: str | Path,
    content: str,
) -> None:
    """使用 UTF-8 覆写一个通过全部 Guardrail 的现有 Python 文件。

    本 Tool 只执行确定性的安全写入，不决定应该修改哪个文件，也不生成
    文件内容。路径、文件类型或内容不符合契约时，异常会直接向上传递。
    """
    # 类型标注不会自动执行运行时检查。写入内容必须明确是文本，避免 bytes
    # 或其他对象被隐式转换后产生不可预测的源文件内容。
    if not isinstance(content, str):
        raise TypeError("content must be a string")

    # 复用与 Apply Edits 预检完全相同的权限契约，避免出现两套判断规则。
    target_path = resolve_writable_file(project_root, requested_path)

    # 明确使用 UTF-8，并采用完整内容覆写语义。异常不在 Tool 内吞掉，
    # 由上层 Node 和后续 Harness 流程负责记录与处理。
    target_path.write_text(content, encoding="utf-8")
