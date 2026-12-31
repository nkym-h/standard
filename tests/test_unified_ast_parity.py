"""Verify Tree-sitter definition changes against Python ast."""

import ast
import unittest

from test_unified_ast_definitions import compare_definitions


def collect_python_definitions(source):
    result = {"functions": {}, "classes": {}}

    def walk(node, scope=()):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            name = ".".join((*scope, node.name))
            category = "classes" if isinstance(node, ast.ClassDef) else "functions"
            result[category][name] = ast.dump(node, include_attributes=False)
            scope = (*scope, node.name)

        for child in ast.iter_child_nodes(node):
            walk(child, scope)

    walk(ast.parse(source))
    return result


def compare_python_definitions(before, after):
    old = collect_python_definitions(before)
    new = collect_python_definitions(after)
    result = {}

    for category in ("functions", "classes"):
        a = old[category]
        b = new[category]
        result[category] = {
            "added": sorted(b.keys() - a.keys()),
            "removed": sorted(a.keys() - b.keys()),
            "modified": sorted(
                name for name in a.keys() & b.keys() if a[name] != b[name]
            ),
        }

    return result


class UnifiedAstParityTests(unittest.TestCase):
    CASES = [
        ("", "def f():\n    return 1\n"),
        ("def f():\n    return 1\n", ""),
        ("def f():\n    return 1\n", "def f():\n    return 2\n"),
        (
            "class A:\n    def f(self):\n        return 1\n",
            "class A:\n    def f(self):\n        return 2\n",
        ),
        ("def old():\n    pass\n", "def new():\n    pass\n"),
        (
            "def outer():\n    def inner():\n        return 1\n    return inner()\n",
            "def outer():\n    def inner():\n        return 2\n    return inner()\n",
        ),
    ]

    def test_definition_change_parity(self):
        for before, after in self.CASES:
            with self.subTest(before=before, after=after):
                self.assertEqual(
                    compare_python_definitions(before, after),
                    compare_definitions(before, after),
                )


if __name__ == "__main__":
    unittest.main()
