from typing import TypedDict


class TestResult(TypedDict):
    command: list[str]
    exit_code: int
    stdout: str
    stderr: str


class CodeFile(TypedDict):
    path: str
    content: str


class EditStep(TypedDict):
    path: str   # 需要修改的相对路径
    instruction: str    # 具体要修改什么
    reason: str     # 为什么这样修改


class ProposedEdit(TypedDict):
    path: str
    content: str


class AgentState(TypedDict):
    task: str
    project_root: str
    test_command: list[str]
    max_repair_attempts: int
    test_runs: list[TestResult]
    analysis: str
    search_queries: list[str]
    related_files: list[str]
    code_context: list[CodeFile]
    edit_plan: list[EditStep]
    proposed_edits: list[ProposedEdit]
    edited_files: list[str]
    verification_passed: bool | None
    final_report: str
