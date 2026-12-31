"""Evaluate Perl and PowerShell structural observations."""

import unittest
from collections import Counter

from tree_sitter import Language, Parser

import tree_sitter_perl
import tree_sitter_powershell


GRAMMARS = {
    "perl": tree_sitter_perl.language(),
    "powershell": tree_sitter_powershell.language(),
}

FUNCTION_TYPES = {
    "perl": {"subroutine_declaration_statement"},
    "powershell": {"function_statement"},
}

BRANCH_TYPES = {
    "perl": {"conditional_statement"},
    "powershell": {"if_statement"},
}

LOOP_TYPES = {
    "perl": {"for_statement", "foreach_statement", "while_statement"},
    "powershell": {"for_statement", "foreach_statement", "while_statement"},
}


def observe(language, source):
    tree = Parser(Language(GRAMMARS[language])).parse(source)
    if tree.root_node.has_error:
        raise ValueError("AST analysis failed")

    counts = Counter()
    stack = [tree.root_node]
    while stack:
        node = stack.pop()
        if node.is_named:
            counts[node.type] += 1
        stack.extend(node.children)

    return {
        "functions": sum(counts[name] for name in FUNCTION_TYPES[language]),
        "branches": sum(counts[name] for name in BRANCH_TYPES[language]),
        "loops": sum(counts[name] for name in LOOP_TYPES[language]),
    }


class PerlPowerShellTests(unittest.TestCase):
    def test_function_and_branch(self):
        cases = {
            "perl": b"sub f { my $x = 1; if ($x) { return $x; } }",
            "powershell": b"function Test-Func {\n param($x)\n if ($x) { return $x }\n}",
        }
        for language, source in cases.items():
            with self.subTest(language=language):
                result = observe(language, source)
                self.assertEqual(result["functions"], 1)
                self.assertEqual(result["branches"], 1)

    def test_function_change(self):
        cases = {
            "perl": (
                b"sub f { return 1; }",
                b"sub f { return 2; } sub added { return 3; }",
            ),
            "powershell": (
                b"function Test-Func { return 1 }",
                b"function Test-Func { return 2 }\nfunction Added-Func { return 3 }",
            ),
        }
        for language, (before, after) in cases.items():
            with self.subTest(language=language):
                old = observe(language, before)
                new = observe(language, after)
                self.assertEqual(new["functions"] - old["functions"], 1)

    def test_failure_is_not_zero(self):
        with self.assertRaises(ValueError):
            observe("powershell", b"function {")


if __name__ == "__main__":
    unittest.main()
