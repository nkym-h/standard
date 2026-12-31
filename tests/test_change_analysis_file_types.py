"""Tests for file format identification in reports."""

import unittest

from scripts.change_analysis.file_types import identify
from scripts.change_analysis.report import build_report


class FileTypeTests(unittest.TestCase):
    def test_identify(self):
        cases = {
            "README.md": "markdown",
            "design.adoc": "asciidoc",
            "settings.toml": "toml",
            "main.tf": "hcl",
            "app.py": "python",
            "unknown.xyz": "unknown",
        }
        for path, expected in cases.items():
            with self.subTest(path=path):
                self.assertEqual(identify(path), expected)

    def test_unobserved_file_keeps_format(self):
        data = {
            "records": {
                "push:test": {
                    "event_id": "push:test",
                    "event_type": "push",
                    "diff": {
                        "additions": 1,
                        "deletions": 0,
                        "files": [
                            {
                                "path": "docs/design.adoc",
                                "additions": 1,
                                "deletions": 0,
                            }
                        ],
                    },
                }
            }
        }

        report = build_report(data)
        item = report["files"][0]

        self.assertEqual(item["language"], "asciidoc")
        self.assertEqual(item["status"], "unobserved")
        self.assertIsNone(item["common"])


if __name__ == "__main__":
    unittest.main()
