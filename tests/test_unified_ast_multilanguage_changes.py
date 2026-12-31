"""Evaluate definition-level changes across programming languages."""

import unittest
from tree_sitter import Language, Parser

from test_unified_ast_multilanguage import GRAMMARS


DEFINITION_TYPES = {
    "c": {"function_definition"},
    "cpp": {"function_definition"},
    "php": {"function_definition", "method_declaration"},
    "bash": {"function_definition"},
    "javascript": {"function_declaration", "method_definition"},
    "typescript": {"function_declaration", "method_definition"},
}

CASES = {
    "c": (
        b"int old(){return 1;}",
        b"int old(){return 2;} int added(){return 3;}",
    ),
    "cpp": (
        b"class A { public: int old(){return 1;} };",
        b"class A { public: int old(){return 2;} int added(){return 3;} };",
    ),
    "php": (
        b"<?php class A { function old(){return 1;} }",
        b"<?php class A { function old(){return 2;} function added(){return 3;} }",
    ),
    "bash": (
        b"old(){ echo one; }",
        b"old(){ echo two; }\nadded(){ echo three; }",
    ),
    "javascript": (
        b"class A { old(){return 1;} }",
        b"class A { old(){return 2;} added(){return 3;} }",
    ),
    "typescript": (
        b"class A { old():number{return 1;} }",
        b"class A { old():number{return 2;} added():number{return 3;} }",
    ),
}


def collect(language, source):
    tree = Parser(Language(GRAMMARS[language])).parse(source)
    if tree.root_node.has_error:
        raise ValueError("AST analysis failed")

    result = {}
    stack = [tree.root_node]

    while stack:
        node = stack.pop()
        if node.type in DEFINITION_TYPES[language]:
            name = None
            name_node = node.child_by_field_name("name")
            if name_node is not None:
                name = source[name_node.start_byte:name_node.end_byte].decode()
            else:
                for child in node.children:
                    if child.type in ("identifier", "name", "word"):
                        name = source[child.start_byte:child.end_byte].decode()
                        break
            if name is None and language in ("c", "cpp"):
                declarator = node.child_by_field_name("declarator")
                if declarator is not None:
                    stack2 = [declarator]
                    while stack2:
                        child = stack2.pop()
                        if child.type in ("identifier", "field_identifier"):
                            name = source[child.start_byte:child.end_byte].decode()
                            break
                        stack2.extend(reversed(child.children))
            if name:
                result[name] = source[node.start_byte:node.end_byte]
        stack.extend(node.children)

    return result


class MultilanguageChangeTests(unittest.TestCase):
    def test_definition_changes(self):
        for language, (before, after) in CASES.items():
            with self.subTest(language=language):
                old = collect(language, before)
                new = collect(language, after)
                self.assertIn("old", old)
                self.assertIn("old", new)
                self.assertIn("added", new)
                self.assertNotEqual(old["old"], new["old"])


if __name__ == "__main__":
    unittest.main()
