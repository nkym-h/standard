import unittest
from scripts.change_analysis.registry import get_parser


class LegacyLanguageTests(unittest.TestCase):
    CASES = {
        ".c": (b"int main(){return 0;}", b"int main(){return 1;}"),
        ".cpp": (b"int f(){return 1;}", b"int f(){return 2;}"),
        ".php": (b"<?php function f(){return 1;}", b"<?php function f(){return 2;}"),
        ".sh": (b"echo old\n", b"echo new\n"),
        ".pl": (b"sub old {}", b"sub new {}"),
        ".ps1": (b"function Old {}", b"function New {}"),
        ".md": (b"# Old\n", b"# New\n"),
        ".adoc": (b"= Old\n", b"= New\n"),
        ".toml": (b"x=1\n", b"x=2\n"),
        ".tf": (b'resource "a" "b" { x = 1 }', b'resource "a" "b" { x = 2 }'),
    }

    def test_supported_languages_detect_changes(self):
        for extension, (before, after) in self.CASES.items():
            with self.subTest(extension=extension):
                selected = get_parser("example" + extension)
                self.assertIsNotNone(selected)
                result = selected[1](before, after)
                self.assertGreater(result["added"] + result["removed"] + result["modified"], 0)
                self.assertEqual(result["diagnostics"], [])


if __name__ == "__main__":
    unittest.main()
