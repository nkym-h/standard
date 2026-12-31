"""Verify analysis status and observation completeness."""

import unittest

import tree_sitter_python

from scripts.change_analysis.unified_ast import observe, compare


NODE_TYPES = {
    "functions": {"function_definition"},
    "classes": {"class_definition"},
    "branches": {"if_statement"},
    "loops": {"for_statement", "while_statement"},
}


class UnifiedAstStatusTests(unittest.TestCase):
    def test_empty_source_is_success_with_zero(self):
        result = observe(b"", tree_sitter_python.language(), NODE_TYPES)
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["metrics"]["functions"], 0)

    def test_invalid_source_is_failed_without_metrics(self):
        result = observe(b"def broken(:\n", tree_sitter_python.language(), NODE_TYPES)
        self.assertEqual(result["status"], "failed")
        self.assertIsNone(result["metrics"])

    def test_comparison_failure_has_no_delta(self):
        result = compare(
            b"def f():\n    return 1\n",
            b"def broken(:\n",
            tree_sitter_python.language(),
            NODE_TYPES,
        )
        self.assertEqual(result["status"], "failed")
        self.assertIsNone(result["delta"])

    def test_valid_zero_delta(self):
        source = b"def f():\n    return 1\n"
        result = compare(source, source, tree_sitter_python.language(), NODE_TYPES)
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["delta"]["functions"], 0)


if __name__ == "__main__":
    unittest.main()
