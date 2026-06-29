# 路径守卫
# 确认最终路径位于规范化后的项目根目录内
# 正常路径、.. 越界、绝对路径和符号链接逃逸

from pathlib import Path


def resolve_safe_path(
    project_root : str | Path,
    requested_path : str | Path
) -> Path:
    requested = Path(requested_path)  # 将请求的路径转换为 Path 对象

    # 安全检查：禁止使用绝对路径，因为绝对路径不受项目根目录约束，
    # 容易造成越权访问。
    if requested.is_absolute():
        raise PermissionError("Absolute paths are not allowed")

    # 解析 project_root 为绝对路径，并启用 strict=True 确保路径存在。
    # 如果路径不存在或无法访问，会抛出 FileNotFoundError 或其他 OSError。
    root = Path(project_root).resolve(strict=True)
    # 检查解析后的项目根路径是否为目录。
    if not root.is_dir():
        raise NotADirectoryError(f"Project root is not a directory: {root}")

    # 拼接请求路径，并解析已有路径部分中的符号链接。
    candidate_path = (root / requested).resolve(strict=False)
    # 如果 candidate 不在 root 下，说明路径越界，拒绝访问。
    if not candidate_path.is_relative_to(root):
        raise PermissionError(f"Path escapes project root: {requested_path}")

    return candidate_path
