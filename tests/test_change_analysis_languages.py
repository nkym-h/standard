"""Tests for Phase 2 standard-library parsers."""

import unittest
from scripts.change_analysis import html_parser, json_parser, delimited_parser


class LanguageParserTests(unittest.TestCase):
    def test_json_add_modify_remove(self):
        result = json_parser.analyze(b"{\"a\":1,\"b\":2}", b"{\"a\":3,\"c\":4}")
        self.assertEqual((result["added"], result["removed"], result["modified"]), (1, 1, 1))

    def test_json_array_positions(self):
        result = json_parser.analyze(b"[1,2]", b"[1,3,4]")
        self.assertEqual((result["added"], result["modified"]), (1, 1))

    def test_csv_cells(self):
        result = delimited_parser.analyze(b"a,b\n1,2\n", b"a,b\n1,3\n4,5\n")
        self.assertEqual((result["added"], result["modified"]), (2, 1))

    def test_tsv_cells(self):
        result = delimited_parser.analyze(b"a\tb\n1\t2\n", b"a\tb\n1\t3\n", delimiter="\t")
        self.assertEqual(result["modified"], 1)

    def test_html_tags(self):
        result = html_parser.analyze(b"<div id=\"a\"></div>", b"<div id=\"b\"></div><p></p>")
        self.assertEqual((result["added"], result["removed"]), (2, 1))


class JavaScriptTypeScriptTests(unittest.TestCase):
    def test_javascript_literal_change(self):
        from scripts.change_analysis import javascript_parser
        result = javascript_parser.analyze(b"const x=1;", b"const x=2;")
        self.assertGreater(result["added"], 0)
        self.assertGreater(result["removed"], 0)

    def test_typescript_literal_change(self):
        from scripts.change_analysis import typescript_parser
        result = typescript_parser.analyze(b"const x:number=1;", b"const x:number=2;")
        self.assertGreater(result["added"], 0)
        self.assertGreater(result["removed"], 0)


class IntegrationTests(unittest.TestCase):
    def test_language_metrics_in_push_record(self):
        import json
        import subprocess
        import tempfile
        from pathlib import Path
        from scripts.analyze_changes import analyze_event
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def git(*args):
                return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()
            git("init", "-q", "-b", "main")
            git("config", "user.name", "Test")
            git("config", "user.email", "test@example.invalid")
            (root / "data.json").write_text(json.dumps({"a": 1}), encoding="utf-8")
            git("add", ".")
            git("commit", "-q", "-m", "base")
            base = git("rev-parse", "HEAD")
            (root / "data.json").write_text(json.dumps({"a": 2}), encoding="utf-8")
            git("add", ".")
            git("commit", "-q", "-m", "change")
            head = git("rev-parse", "HEAD")
            payload = {"before": base, "after": head, "ref": "refs/heads/main", "repository": {"full_name": "example/project"}}
            result = analyze_event(root, "push", payload)
            self.assertEqual(result["language_metrics"]["json"]["modified"], 1)


class AdditionalParserTests(unittest.TestCase):
    def test_css_change(self):
        from scripts.change_analysis import css_parser
        result = css_parser.analyze(b"a{color:red}", b"a{color:blue}")
        self.assertGreater(result["added"], 0)
        self.assertGreater(result["removed"], 0)

    def test_yaml_change(self):
        from scripts.change_analysis import yaml_parser
        result = yaml_parser.analyze(b"a: 1", b"a: 2")
        self.assertEqual(result["modified"], 1)

    def test_sql_change(self):
        from scripts.change_analysis import sql_parser
        result = sql_parser.analyze(b"SELECT 1", b"SELECT 2")
        self.assertGreater(result["added"], 0)
        self.assertGreater(result["removed"], 0)


class ParserErrorTests(unittest.TestCase):
    def test_invalid_json_yaml_javascript(self):
        from scripts.change_analysis import json_parser, yaml_parser, javascript_parser
        cases = [(json_parser, b"{invalid}"), (yaml_parser, b"a: ["), (javascript_parser, b"const =")]
        for parser, source in cases:
            with self.subTest(parser=parser.__name__):
                with self.assertRaises(Exception):
                    parser.analyze(source, b"{}")


if __name__ == "__main__":
    unittest.main()
