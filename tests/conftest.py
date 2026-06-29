"""共享测试夹具：为每个 Node 提供完整且彼此隔离的 Agent State。"""

import sys

import pytest


@pytest.fixture
def state_factory():
    """返回一个可按测试需要覆盖字段的 State 工厂。"""

    def make_state(project_root: str, **overrides):
        state = {
            "task": "修复测试失败",
            "project_root": project_root,
            "test_command": [sys.executable, "-m", "pytest"],
            "max_repair_attempts": 3,
            "test_runs": [],
            "analysis": "",
            "search_queries": [],
            "related_files": [],
            "code_context": [],
            "edit_plan": [],
            "proposed_edits": [],
            "edited_files": [],
            "verification_passed": None,
            "final_report": "",
        }
        state.update(overrides)
        return state

    return make_state
