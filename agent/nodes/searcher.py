"""根据模型生成的文件内容搜索关键词 生成FilePath到State内"""

from agent.state import AgentState
from agent.traces.trace_logger import log_trace
from agent.tools.search_code import search_code


def searcher_node(state: AgentState) -> dict[str, list[str]]:
    """使用 State 中的搜索词查找代码，并返回相关文件路径。"""
    # Searcher 依赖 Analyzer 产生的结构化搜索词。缺少搜索词说明上游节点
    # 没有履行 State 契约，此时不能用整段自然语言分析代替查询。
    if not state["search_queries"]:
        raise ValueError("Searcher requires at least one search query")

    log_trace(
        node="searcher",
        event="started",
        details={"search_query_count": len(state["search_queries"])},
    )

    # 多个关键词可能命中同一个文件，使用集合可以去除重复路径。
    matched_files: set[str] = set()

    for query in state["search_queries"]:
        query_matches = search_code(
            project_root=state["project_root"],
            query=query,
        )
        matched_files.update(query_matches)

    # 集合没有稳定顺序；排序可以让相同输入产生确定的 State 更新。
    related_files = sorted(matched_files)

    log_trace(
        node="searcher",
        event="completed",
        details={"related_file_count": len(related_files)},
    )

    # Node 不原地修改 State，只返回自己负责的 related_files 字段。
    return {"related_files": related_files}
