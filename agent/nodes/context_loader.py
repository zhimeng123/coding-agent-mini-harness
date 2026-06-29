"""加载相关文件的内容到State中"""
from agent.state import AgentState, CodeFile
from agent.tools.read_file import read_file
from agent.traces.trace_logger import log_trace

def context_loader_node(
    state: AgentState
) -> dict[str, list[CodeFile]]:
    unique_paths = sorted(set(state["related_files"]))

    log_trace(
        node="context_loader_node",
        event="started",
        details={"related_file_count": len(unique_paths)}
    )

    code_context: list[CodeFile] = []
    for file_path in unique_paths:
        content = read_file(
            project_root=state["project_root"],
            requested_path=file_path,
        )
        code_context.append(
            CodeFile(
                path=file_path,
                content=content,
            )
        )

    log_trace(
        node="context_loader_node",
        event="completed",
        details={"loaded_file_count": len(code_context)}
    )
    return {"code_context": code_context}