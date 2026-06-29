"""Apply Edits 节点：预检候选修改，然后执行真实文件写入。"""

from agent.state import AgentState
from agent.tools.read_file import read_file
from agent.tools.write_file import resolve_writable_file, write_file
from agent.traces.trace_logger import log_trace


def apply_edits_node(state: AgentState) -> dict[str, list[str]]:
    """安全应用全部候选修改，并返回成功写入的相对路径。"""
    if not state["edit_plan"]:
        raise ValueError("Apply Edits requires at least one edit plan item")

    if not state["proposed_edits"]:
        raise ValueError("Apply Edits requires at least one proposed edit")

    # 计划路径是本次写操作的授权集合。重复计划表示 State 契约已经损坏，
    # 不能继续执行有副作用的操作。
    planned_paths = [step["path"] for step in state["edit_plan"]]
    if len(set(planned_paths)) != len(planned_paths):
        raise ValueError("Apply Edits received duplicate planned paths")
    planned_path_set = set(planned_paths)

    # 将候选内容按路径索引，同时验证候选集合没有遗漏、重复或越权路径。
    proposed_content_by_path: dict[str, str] = {}
    for proposed_edit in state["proposed_edits"]:
        path = proposed_edit["path"]
        content = proposed_edit["content"]

        if not isinstance(path, str) or not path.strip():
            raise ValueError("Every proposed edit path must be a non-empty string")
        if not isinstance(content, str) or not content.strip():
            raise ValueError("Every proposed edit content must be a non-empty string")

        path = path.strip()
        if path not in planned_path_set:
            raise ValueError(f"Apply Edits received an unplanned file: {path}")
        if path in proposed_content_by_path:
            raise ValueError(f"Apply Edits received a duplicate file: {path}")
        proposed_content_by_path[path] = content

    if set(proposed_content_by_path) != planned_path_set:
        raise ValueError("Apply Edits is missing one or more planned files")

    # code_context 保存 Editor 生成修改时看到的原始版本。应用前重新读取磁盘，
    # 可以阻止 Agent 覆盖在此期间由用户或其他进程修改过的文件。
    original_content_by_path: dict[str, str] = {}
    for code_file in state["code_context"]:
        path = code_file["path"]
        if path in original_content_by_path:
            raise ValueError(f"Apply Edits received duplicate code context: {path}")
        original_content_by_path[path] = code_file["content"]

    missing_context = planned_path_set - set(original_content_by_path)
    if missing_context:
        missing = ", ".join(sorted(missing_context))
        raise ValueError(f"Apply Edits is missing code context for: {missing}")

    log_trace(
        node="apply_edits",
        event="started",
        details={"planned_file_count": len(planned_paths)},
    )

    # 第一轮只做预检，不产生写入：所有目标必须通过 Path Guard、普通文件
    # 检查和 Edit Guard，并且磁盘内容必须仍与 Editor 读取的版本一致。
    for path in planned_paths:
        resolve_writable_file(
            project_root=state["project_root"],
            requested_path=path,
        )
        current_content = read_file(
            project_root=state["project_root"],
            requested_path=path,
        )
        if current_content != original_content_by_path[path]:
            raise RuntimeError(
                f"Edit target changed after context loading: {path}"
            )

    # 只有全部目标完成预检后才开始写入。使用计划顺序可以让执行轨迹稳定，
    # 而每一次真实写操作仍会由 write_file 再次执行完整 Guardrail。
    # 重试时保留此前轮次修改过的路径，同时维持首次出现顺序。
    edited_files = list(dict.fromkeys(state["edited_files"]))
    for path in planned_paths:
        write_file(
            project_root=state["project_root"],
            requested_path=path,
            content=proposed_content_by_path[path],
        )
        if path not in edited_files:
            edited_files.append(path)

    log_trace(
        node="apply_edits",
        event="completed",
        details={"edited_file_count": len(edited_files)},
    )

    return {"edited_files": edited_files}
