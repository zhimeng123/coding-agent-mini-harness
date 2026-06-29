"""Step 9–18 顺序烟雾测试：在 LangGraph 接入前验证完整 State 数据流。"""

import json
import sys
from pathlib import Path

import pytest

from agent.nodes.analyzer import analyzer_node
from agent.nodes.apply_edits import apply_edits_node
from agent.nodes.context_loader import context_loader_node
from agent.nodes.editor import editor_node
from agent.nodes.planner import planner_node
from agent.nodes.searcher import searcher_node
from agent.nodes.tester import tester_node as run_tester_node
from agent.nodes.verifier import verifier_node


def test_step_9_to_18_flow(
    tmp_path: Path,
    state_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "math_utils.py"
    test_file = tmp_path / "test_math.py"
    source.write_text("def add(a, b):\n    return a - b\n", encoding="utf-8")
    test_file.write_text(
        "from math_utils import add\n\ndef test_add():\n    assert add(2, 3) == 5\n",
        encoding="utf-8",
    )

    state = state_factory(str(tmp_path), task="修复 add 测试失败")
    failed = {
        "command": [sys.executable, "-m", "pytest"],
        "exit_code": 1,
        "stdout": "test_add FAILED",
        "stderr": "AssertionError",
    }
    passed = {
        "command": [sys.executable, "-m", "pytest"],
        "exit_code": 0,
        "stdout": "1 passed",
        "stderr": "",
    }
    test_results = iter([failed, passed])
    monkeypatch.setattr(
        "agent.nodes.tester.run_command",
        lambda **_: next(test_results),
    )

    analysis = {
        "analysis": "测试事实：test_add 失败；原因假设：add 实现错误。",
        "search_queries": ["add"],
    }
    plan = {
        "edit_plan": [
            {
                "path": "math_utils.py",
                "instruction": "将减法改成加法",
                "reason": "符合 add 语义",
            }
        ]
    }
    edits = {
        "proposed_edits": [
            {
                "path": "math_utils.py",
                "content": "def add(a, b):\n    return a + b\n",
            }
        ]
    }
    monkeypatch.setattr(
        "agent.nodes.analyzer.chat_with_deepseek",
        lambda **_: json.dumps(analysis, ensure_ascii=False),
    )
    monkeypatch.setattr(
        "agent.nodes.planner.chat_with_deepseek",
        lambda **_: json.dumps(plan, ensure_ascii=False),
    )
    monkeypatch.setattr(
        "agent.nodes.editor.chat_with_deepseek",
        lambda **_: json.dumps(edits, ensure_ascii=False),
    )

    # Trace 在各自模块中按名称导入，因此逐一替换，避免测试输出噪声。
    for module in (
        "tester",
        "analyzer",
        "searcher",
        "context_loader",
        "planner",
        "editor",
        "apply_edits",
        "verifier",
    ):
        monkeypatch.setattr(f"agent.nodes.{module}.log_trace", lambda **_: None)

    # dict.update 模拟 LangGraph 将每个 Node 的部分更新合并进 State。
    state.update(run_tester_node(state))
    state.update(analyzer_node(state))
    state.update(searcher_node(state))
    state.update(context_loader_node(state))
    state.update(planner_node(state))
    state.update(editor_node(state))
    state.update(apply_edits_node(state))
    state.update(run_tester_node(state))
    state.update(verifier_node(state))

    assert [result["exit_code"] for result in state["test_runs"]] == [1, 0]
    assert state["related_files"] == ["math_utils.py", "test_math.py"]
    assert state["edited_files"] == ["math_utils.py"]
    assert source.read_text(encoding="utf-8") == (
        "def add(a, b):\n    return a + b\n"
    )
    assert state["verification_passed"] is True
