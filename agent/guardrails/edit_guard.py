"""编辑权限守卫：限制 Coding Agent 可以修改的文件类型。"""

from pathlib import Path


ALLOWED_EDIT_SUFFIX = ".py"


def validate_edit_path(path: Path) -> None:
    """确认目标路径属于当前 MVP 允许编辑的 Python 文件类型。

    ``path`` 必须先由 Path Guard 解析为安全路径。本函数只负责文件类型
    权限，不检查路径是否位于 sandbox，也不执行任何文件读写。
    """
    # 类型标注不会在运行时自动生效。Guardrail 位于安全边界，因此对调用
    # 契约进行显式验证，避免错误类型产生含糊的 AttributeError。
    if not isinstance(path, Path):
        raise TypeError("path must be a pathlib.Path")

    # 使用严格、区分大小写的白名单。当前 MVP 只允许编辑标准的 .py 文件；
    # .PY、配置文件、隐藏文件和无扩展名文件都不在授权范围内。
    if path.suffix != ALLOWED_EDIT_SUFFIX:
        raise PermissionError(
            f"Editing files with suffix '{path.suffix}' is not allowed"
        )
