"""Additional Tree-sitter acceptance tests."""

import unittest

from test_unified_ast_multilanguage import GRAMMARS, observe
from test_unified_ast_multilanguage_changes import collect


class UnifiedAstAcceptanceTests(unittest.TestCase):
    def test_rename(self):
        cases = {
            "c": (b"int old(){return 1;}", b"int renamed(){return 1;}"),
            "cpp": (b"int old(){return 1;}", b"int renamed(){return 1;}"),
            "php": (b"<?php function old(){return 1;}", b"<?php function renamed(){return 1;}"),
            "bash": (b"old(){ echo ok; }", b"renamed(){ echo ok; }"),
            "javascript": (b"function old(){return 1;}", b"function renamed(){return 1;}"),
            "typescript": (b"function old():number{return 1;}", b"function renamed():number{return 1;}"),
        }
        for language, (before, after) in cases.items():
            with self.subTest(language=language):
                old = collect(language, before)
                new = collect(language, after)
                self.assertEqual(sorted(old), ["old"])
                self.assertEqual(sorted(new), ["renamed"])

    def test_control_structure_delta(self):
        cases = {
            "c": (b"int f(){return 0;}", b"int f(){if(1){return 1;}return 0;}"),
            "cpp": (b"int f(){return 0;}", b"int f(){if(1){return 1;}return 0;}"),
            "php": (b"<?php function f(){return 0;}", b"<?php function f(){if(true){return 1;}return 0;}"),
            "bash": (b"f(){ echo ok; }", b"f(){ if true; then echo ok; fi; }"),
            "javascript": (b"function f(){return 0;}", b"function f(){if(true){return 1;}return 0;}"),
            "typescript": (b"function f():number{return 0;}", b"function f():number{if(true){return 1;}return 0;}"),
        }
        for language, (before, after) in cases.items():
            with self.subTest(language=language):
                old = observe(language, before)
                new = observe(language, after)
                self.assertEqual(new["branches"] - old["branches"], 1)

    def test_no_change(self):
        for language in GRAMMARS:
            with self.subTest(language=language):
                source = {
                    "c": b"int f(){return 1;}",
                    "cpp": b"int f(){return 1;}",
                    "php": b"<?php function f(){return 1;}",
                    "bash": b"f(){ echo ok; }",
                    "javascript": b"function f(){return 1;}",
                    "typescript": b"function f():number{return 1;}",
                }[language]
                self.assertEqual(
                    collect(language, source),
                    collect(language, source),
                )


if __name__ == "__main__":
    unittest.main()
