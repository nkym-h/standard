"""Evaluate Python AST and Tree-sitter structural observations."""

import ast
import unittest
from collections import Counter

from tree_sitter import Language, Parser
import tree_sitter_python


def observe_python_ast(source: str) -> Counter:
    tree = ast.parse(source)
    nodes = list(ast.walk(tree))
    return Counter({
        "functions": sum(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) for n in nodes),
        "classes": sum(isinstance(n, ast.ClassDef) for n in nodes),
        "branches": sum(isinstance(n, ast.If) for n in nodes),
        "loops": sum(isinstance(n, (ast.For, ast.AsyncFor, ast.While)) for n in nodes),
    })


def observe_tree_sitter(source: str) -> Counter:
    tree = Parser(Language(tree_sitter_python.language())).parse(source.encode())
    if tree.root_node.has_error:
        raise ValueError("AST analysis failed")

    counts = Counter()
    stack = [tree.root_node]
    while stack:
        node = stack.pop()
        if node.is_named:
            counts[node.type] += 1
        stack.extend(node.children)

    return Counter({
        "functions": counts["function_definition"],
        "classes": counts["class_definition"],
        "branches": counts["if_statement"],
        "loops": counts["for_statement"] + counts["while_statement"],
    })


class UnifiedAstEvaluationTests(unittest.TestCase):
    CASES = {
        "empty": "",
        "function": "def f():\n    return 1\n",
        "class_method": "class A:\n    def f(self):\n        return 1\n",
        "nested": "def outer():\n    def inner():\n        return 1\n    return inner()\n",
        "branch": "def f(x):\n    if x:\n        return 1\n    return 0\n",
        "loop": "def f():\n    for x in range(3):\n        pass\n    while False:\n        break\n",
        "async": "async def f():\n    return 1\n",
    }

    def test_common_observations_match(self):
        for name, source in self.CASES.items():
            with self.subTest(case=name):
                self.assertEqual(
                    observe_python_ast(source),
                    observe_tree_sitter(source),
                )

    def test_analysis_failure_is_not_zero(self):
        with self.assertRaises(ValueError):
            observe_tree_sitter("def broken(:\n")


if __name__ == "__main__":
    unittest.main()
