from agent.guardrails.path_guard import resolve_safe_path


def read_file(
    project_root: str,
    requested_path: str,
) -> str:
    candidate_path = resolve_safe_path(project_root, requested_path)
    return candidate_path.read_text(encoding="utf-8")
