"""Deterministic change-size assessment based on existing metrics."""

SCORING_VERSION = 1


def assess(record: dict) -> dict:
    diff = record.get("diff", {})
    ast = record.get("ast_changes", {})
    languages = record.get("language_metrics", {})

    lines = diff.get("additions", 0) + diff.get("deletions", 0)
    files = diff.get("files_changed", 0)

    ast_count = sum(
        ast.get(kind, {}).get(metric, 0)
        for kind in ("functions", "classes")
        for metric in ("added", "removed", "modified")
    )

    language_count = sum(
        values.get(metric, 0)
        for values in languages.values()
        for metric in ("added", "removed", "modified")
    )

    components = {
        "git": min(50, lines + files * 2),
        "python_ast": min(25, ast_count * 5),
        "languages": min(25, language_count * 2),
    }

    score = min(100, sum(components.values()))

    if score == 0:
        level = "none"
    elif score < 20:
        level = "small"
    elif score < 60:
        level = "medium"
    else:
        level = "large"

    return {
        "scoring_version": SCORING_VERSION,
        "score": score,
        "level": level,
        "insufficient_change_candidate": 0 < score < 20,
        "components": components,
    }
