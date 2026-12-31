"""Verify scoped definitions and loop observations."""

import unittest
from collections import Counter

from tree_sitter import Language, Parser

from test_unified_ast_multilanguage import GRAMMARS


CLASS_TYPES = {
    "cpp": {"class_specifier"},
    "php": {"class_declaration"},
    "javascript": {"class_declaration"},
    "typescript": {"class_declaration"},
}

FUNCTION_TYPES = {
    "cpp": {"function_definition"},
    "php": {"method_declaration"},
    "javascript": {"method_definition"},
    "typescript": {"method_definition"},
}

LOOP_TYPES = {
    "c": {"for_statement", "while_statement", "do_statement"},
    "cpp": {"for_statement", "while_statement", "do_statement"},
    "php": {"for_statement", "while_statement", "do_statement", "foreach_statement"},
    "bash": {"for_statement", "while_statement", "until_statement"},
    "javascript": {"for_statement", "while_statement", "do_statement", "for_in_statement"},
    "typescript": {"for_statement", "while_statement", "do_statement", "for_in_statement"},
}


def nodes(root):
    stack = [root]
    while stack:
        node = stack.pop()
        yield node
        stack.extend(reversed(node.children))


def scoped_methods(language, source):
    root = Parser(Language(GRAMMARS[language])).parse(source).root_node
    if root.has_error:
        raise ValueError("AST analysis failed")

    result = []

    def walk(node, scope=()):
        if node.type in CLASS_TYPES[language]:
            name_node = node.child_by_field_name("name")
            if name_node:
                scope = (*scope, source[name_node.start_byte:name_node.end_byte].decode())

        if node.type in FUNCTION_TYPES[language]:
            name_node = node.child_by_field_name("name")
            if name_node is None and language == "cpp":
                declarator = node.child_by_field_name("declarator")
                if declarator:
                    name_node = next(
                        (n for n in nodes(declarator)
                         if n.type in {"identifier", "field_identifier"}),
                        None,
                    )
            if name_node:
                name = source[name_node.start_byte:name_node.end_byte].decode()
                result.append(".".join((*scope, name)))

        for child in node.children:
            walk(child, scope)

    walk(root)
    return sorted(result)


def count_loops(language, source):
    root = Parser(Language(GRAMMARS[language])).parse(source).root_node
    if root.has_error:
        raise ValueError("AST analysis failed")
    counts = Counter(n.type for n in nodes(root) if n.is_named)
    return sum(counts[name] for name in LOOP_TYPES[language])


class ScopeLoopTests(unittest.TestCase):
    def test_scoped_methods(self):
        cases = {
            "cpp": b"class A { public: int f(){return 1;} }; class B { public: int f(){return 2;} };",
            "php": b"<?php class A { function f(){return 1;} } class B { function f(){return 2;} }",
            "javascript": b"class A { f(){return 1;} } class B { f(){return 2;} }",
            "typescript": b"class A { f():number{return 1;} } class B { f():number{return 2;} }",
        }
        for language, source in cases.items():
            with self.subTest(language=language):
                self.assertEqual(scoped_methods(language, source), ["A.f", "B.f"])

    def test_loop_delta(self):
        cases = {
            "c": (b"int f(){return 0;}", b"int f(){for(int i=0;i<3;i++){} return 0;}"),
            "cpp": (b"int f(){return 0;}", b"int f(){for(int i=0;i<3;i++){} return 0;}"),
            "php": (b"<?php function f(){return 0;}", b"<?php function f(){while(true){break;}return 0;}"),
            "bash": (b"f(){ echo ok; }", b"f(){ for x in a b; do echo $x; done; }"),
            "javascript": (b"function f(){return 0;}", b"function f(){for(let i=0;i<3;i++){}return 0;}"),
            "typescript": (b"function f():number{return 0;}", b"function f():number{for(let i=0;i<3;i++){}return 0;}"),
        }
        for language, (before, after) in cases.items():
            with self.subTest(language=language):
                self.assertEqual(count_loops(language, after) - count_loops(language, before), 1)


if __name__ == "__main__":
    unittest.main()
