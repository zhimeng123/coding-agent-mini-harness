# 模型生成命令的检测


import sys


def validate_test_command(command: list[str]) -> None:
    # 验证测试命令是否严格等于 [sys.executable, "-m", "pytest"].
    if not isinstance(command, list) or len(command) == 0:
        raise PermissionError(f"Invalid command: must be a non-empty list, got {type(command).__name__}")

    # 必须精确匹配长度3
    if len(command) != 3:
        raise PermissionError(f"Invalid Command: expected exactly 3 elements, got {len(command)}: {command}")

    # 逐个元素精确比较
    expected = [sys.executable, "-m", "pytest"]
    if command != expected:
        raise PermissionError(f"Invalid command: only '{sys.executable} -m pytest' is allowed, got {command}")
