"""Verify grammar registration and common structural observations."""

import unittest

from scripts.change_analysis.grammars import GRAMMARS, EXTENSIONS
from scripts.change_analysis.structural_nodes import NODE_TYPES
from scripts.change_analysis.unified_ast import observe


class GrammarIntegrationTests(unittest.TestCase):
    def test_grammar_and_node_configuration(self):
        self.assertEqual(set(GRAMMARS), set(NODE_TYPES))
        self.assertTrue(set(EXTENSIONS.values()).issubset(GRAMMARS))

    def test_python_observation(self):
        result = observe(
            b"def f(x):\n    if x:\n        return 1\n    return 0\n",
            GRAMMARS["python"],
            NODE_TYPES["python"],
        )
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["metrics"]["functions"], 1)
        self.assertEqual(result["metrics"]["branches"], 1)


if __name__ == "__main__":
    unittest.main()
