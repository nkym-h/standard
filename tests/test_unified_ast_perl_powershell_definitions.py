"""Verify Perl and PowerShell definition-level changes."""

import unittest
from tree_sitter import Language, Parser

from test_unified_ast_perl_powershell import GRAMMARS, FUNCTION_TYPES


def collect(language, source):
    root = Parser(Language(GRAMMARS[language])).parse(source).root_node
    if root.has_error:
        raise ValueError("AST analysis failed")

    result = {}
    stack = [root]

    while stack:
        node = stack.pop()
        if node.type in FUNCTION_TYPES[language]:
            name_node = node.child_by_field_name("name")
            if name_node is None and language == "powershell":
                name_node = next(
                    (child for child in node.children if child.type == "function_name"),
                    None,
                )
            if name_node is None:
                raise ValueError("Function name not found")
            name = source[name_node.start_byte:name_node.end_byte].decode()
            result[name] = source[node.start_byte:node.end_byte]
        stack.extend(node.children)

    return result


class PerlPowerShellDefinitionTests(unittest.TestCase):
    CASES = {
        "perl": (
            b"sub old { return 1; }",
            b"sub old { return 2; } sub added { return 3; }",
        ),
        "powershell": (
            b"function Old-Func { return 1 }",
            b"function Old-Func { return 2 }\nfunction Added-Func { return 3 }",
        ),
    }

    def test_definition_changes(self):
        for language, (before, after) in self.CASES.items():
            with self.subTest(language=language):
                old = collect(language, before)
                new = collect(language, after)
                self.assertEqual(len(old), 1)
                self.assertEqual(len(new), 2)
                self.assertNotEqual(
                    old[next(iter(old))],
                    new[next(iter(old))],
                )

    def test_failure_is_not_zero(self):
        with self.assertRaises(ValueError):
            collect("powershell", b"function {")


if __name__ == "__main__":
    unittest.main()
