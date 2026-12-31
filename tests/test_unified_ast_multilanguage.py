"""Evaluate structural nodes across programming languages."""

import unittest
from collections import Counter

from tree_sitter import Language, Parser

import tree_sitter_c
import tree_sitter_cpp
import tree_sitter_php
import tree_sitter_bash
import tree_sitter_javascript
import tree_sitter_typescript


GRAMMARS = {
    "c": tree_sitter_c.language(),
    "cpp": tree_sitter_cpp.language(),
    "php": tree_sitter_php.language_php(),
    "bash": tree_sitter_bash.language(),
    "javascript": tree_sitter_javascript.language(),
    "typescript": tree_sitter_typescript.language_typescript(),
}

SAMPLES = {
    "c": b"int f(int x){if(x){return 1;}return 0;}",
    "cpp": b"class A { public: int f(){return 1;} };",
    "php": b"<?php class A { function f(){ if(true){return 1;} } }",
    "bash": b"f(){ if true; then echo ok; fi; }",
    "javascript": b"class A { f(x){if(x)return 1;} }",
    "typescript": b"class A { f(x:number):number {if(x)return 1;return 0;} }",
}

STRUCTURAL_NODES = {
    "c": {"functions": {"function_definition"}, "classes": set(), "branches": {"if_statement"}},
    "cpp": {"functions": {"function_definition"}, "classes": {"class_specifier"}, "branches": {"if_statement"}},
    "php": {"functions": {"function_definition", "method_declaration"}, "classes": {"class_declaration"}, "branches": {"if_statement"}},
    "bash": {"functions": {"function_definition"}, "classes": set(), "branches": {"if_statement"}},
    "javascript": {"functions": {"function_declaration", "method_definition"}, "classes": {"class_declaration"}, "branches": {"if_statement"}},
    "typescript": {"functions": {"function_declaration", "method_definition"}, "classes": {"class_declaration"}, "branches": {"if_statement"}},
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
        metric: sum(counts[name] for name in names)
        for metric, names in STRUCTURAL_NODES[language].items()
    }


class MultilanguageAstTests(unittest.TestCase):
    def test_samples(self):
        for language, source in SAMPLES.items():
            with self.subTest(language=language):
                result = observe(language, source)
                self.assertEqual(result["functions"], 1)
                self.assertEqual(result["classes"], int(language in {"cpp", "php", "javascript", "typescript"}))
                self.assertEqual(result["branches"], int(language != "cpp"))

    def test_failure_is_not_zero(self):
        with self.assertRaises(ValueError):
            observe("c", b"int f( {")


if __name__ == "__main__":
    unittest.main()
