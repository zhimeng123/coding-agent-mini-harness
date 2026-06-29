"""calculator 模块的行为测试。"""

from calculator import add


def test_add_returns_sum() -> None:
    assert add(2, 3) == 5
