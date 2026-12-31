"""Definition-level structural observations."""

from tree_sitter import Language, Parser


DEFINITION_TYPES = {
    "python": {"function_definition": "functions", "class_definition": "classes"},
    "c": {"function_definition": "functions"},
    "cpp": {"function_definition": "functions", "class_specifier": "classes"},
    "php": {"function_definition": "functions", "method_declaration": "functions", "class_declaration": "classes"},
    "javascript": {"function_declaration": "functions", "method_definition": "functions", "class_declaration": "classes"},
    "typescript": {"function_declaration": "functions", "method_definition": "functions", "class_declaration": "classes"},
    "bash": {"function_definition": "functions"},
    "perl": {"subroutine_declaration_statement": "functions"},
    "powershell": {"function_statement": "functions"},
}


def collect(source: bytes | None, grammar, language: str) -> dict:
    if source is None:
        return {"functions": {}, "classes": {}}

    root = Parser(Language(grammar)).parse(source).root_node
    if root.has_error:
        raise ValueError("AST analysis failed")

    result = {"functions": {}, "classes": {}}

    def find_name(node):
        name = node.child_by_field_name("name")
        if name is not None:
            return name

        if language in {"c", "cpp"}:
            declarator = node.child_by_field_name("declarator")
            if declarator is not None:
                stack = [declarator]
                while stack:
                    current = stack.pop()
                    if current.type in {"identifier", "field_identifier"}:
                        return current
                    stack.extend(reversed(current.children))

        if language == "powershell":
            return next(
                (child for child in node.children if child.type == "function_name"),
                None,
            )
        return None

    def walk(node, scope=()):
        category = DEFINITION_TYPES[language].get(node.type)
        if category:
            name_node = find_name(node)
            if name_node is None:
                raise ValueError(f"Definition name not found: {node.type}")
            name = source[name_node.start_byte:name_node.end_byte].decode("utf-8")
            qualified_name = ".".join((*scope, name))
            result[category][qualified_name] = source[node.start_byte:node.end_byte]
            scope = (*scope, name)

        for child in node.children:
            walk(child, scope)

    walk(root)
    return result


def compare(before: bytes | None, after: bytes | None, grammar, language: str) -> dict:
    try:
        old = collect(before, grammar, language)
        new = collect(after, grammar, language)
    except (ValueError, UnicodeError) as error:
        return {"status": "failed", "changes": None, "diagnostics": [{"message": str(error)}]}

    changes = {}
    for category in ("functions", "classes"):
        a = old[category]
        b = new[category]
        added = sorted(b.keys() - a.keys())
        removed = sorted(a.keys() - b.keys())
        modified = sorted(name for name in a.keys() & b.keys() if a[name] != b[name])
        changes[category] = {
            "added": len(added),
            "removed": len(removed),
            "modified": len(modified),
            "added_names": added,
            "removed_names": removed,
            "modified_names": modified,
        }

    return {"status": "success", "changes": changes, "diagnostics": []}
