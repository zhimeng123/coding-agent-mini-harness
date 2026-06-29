from agent.guardrails.path_guard import resolve_safe_path


def search_code(
    project_root: str,
    query: str,
) -> list[str]:
    if not isinstance(query, str):
        raise TypeError("query must be a string")
    if query == "":
        raise ValueError("query must not be empty")

    matches: list[str] = []
    root = resolve_safe_path(project_root, ".")

    for candidate in root.rglob("*.py"):
        if candidate.is_symlink() or not candidate.is_file():
            continue

        content = candidate.read_text(encoding="utf-8")
        if query in content:
            relative_path = candidate.relative_to(root).as_posix()
            matches.append(relative_path)

    return sorted(matches)