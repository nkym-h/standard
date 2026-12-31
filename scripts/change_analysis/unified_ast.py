"""Unified structural observations using Tree-sitter."""

from collections import Counter

from tree_sitter import Language, Parser


def observe(source: bytes | None, grammar, node_types: dict) -> dict:
    """Observe structural elements without evaluating code quality."""
    if source is None:
        return {
            "status": "success",
            "metrics": {key: 0 for key in node_types},
            "diagnostics": [],
        }

    tree = Parser(Language(grammar)).parse(source)
    if tree.root_node.has_error:
        return {
            "status": "failed",
            "metrics": None,
            "diagnostics": [{"message": "AST analysis failed"}],
        }

    counts = Counter()
    stack = [tree.root_node]
    while stack:
        node = stack.pop()
        if node.is_named:
            counts[node.type] += 1
        stack.extend(node.children)

    return {
        "status": "success",
        "metrics": {
            metric: sum(counts[name] for name in names)
            for metric, names in node_types.items()
        },
        "diagnostics": [],
    }


def compare(before: bytes | None, after: bytes | None, grammar, node_types: dict) -> dict:
    """Compare structural observations without scoring."""
    old = observe(before, grammar, node_types)
    new = observe(after, grammar, node_types)

    if old["status"] != "success" or new["status"] != "success":
        return {
            "status": "failed",
            "before": old,
            "after": new,
            "delta": None,
        }

    return {
        "status": "success",
        "before": old,
        "after": new,
        "delta": {
            key: new["metrics"][key] - old["metrics"][key]
            for key in node_types
        },
    }
