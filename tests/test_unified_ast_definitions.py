"""Compare Python definitions using Tree-sitter."""

import unittest

from tree_sitter import Language, Parser
import tree_sitter_python


def collect_definitions(source: str):
    data = source.encode("utf-8")
    tree = Parser(Language(tree_sitter_python.language())).parse(data)
    if tree.root_node.has_error:
        raise ValueError("AST analysis failed")

    definitions = {"functions": {}, "classes": {}}

    def walk(node, scope=()):
        if node.type in ("function_definition", "class_definition"):
            name_node = node.child_by_field_name("name")
            if name_node is None:
                raise ValueError("Definition name not found")

            name = data[name_node.start_byte:name_node.end_byte].decode("utf-8")
            qualified_name = ".".join((*scope, name))
            category = "classes" if node.type == "class_definition" else "functions"
            definitions[category][qualified_name] = data[node.start_byte:node.end_byte]
            scope = (*scope, name)

        for child in node.children:
            walk(child, scope)

    walk(tree.root_node)
    return definitions


def compare_definitions(before: str, after: str):
    old = collect_definitions(before)
    new = collect_definitions(after)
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


class DefinitionComparisonTests(unittest.TestCase):
    def test_function_added(self):
        result = compare_definitions("", "def f():\n    return 1\n")
        self.assertEqual(result["functions"]["added"], ["f"])

    def test_function_removed(self):
        result = compare_definitions("def f():\n    return 1\n", "")
        self.assertEqual(result["functions"]["removed"], ["f"])

    def test_function_body_modified(self):
        result = compare_definitions(
            "def f():\n    return 1\n",
            "def f():\n    return 2\n",
        )
        self.assertEqual(result["functions"]["modified"], ["f"])

    def test_nested_function(self):
        result = compare_definitions(
            "def outer():\n    def inner():\n        return 1\n    return inner()\n",
            "def outer():\n    def inner():\n        return 2\n    return inner()\n",
        )
        self.assertIn("outer.inner", result["functions"]["modified"])

    def test_class_method(self):
        result = compare_definitions(
            "class A:\n    def f(self):\n        return 1\n",
            "class A:\n    def f(self):\n        return 2\n",
        )
        self.assertEqual(result["functions"]["modified"], ["A.f"])
        self.assertEqual(result["classes"]["modified"], ["A"])

    def test_rename(self):
        result = compare_definitions(
            "def old():\n    pass\n",
            "def new():\n    pass\n",
        )
        self.assertEqual(result["functions"]["added"], ["new"])
        self.assertEqual(result["functions"]["removed"], ["old"])

    def test_no_change(self):
        source = "def f():\n    return 1\n"
        result = compare_definitions(source, source)
        self.assertEqual(result["functions"]["modified"], [])


if __name__ == "__main__":
    unittest.main()
