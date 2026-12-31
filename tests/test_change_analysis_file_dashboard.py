"""Tests for file-level change observations."""

import unittest

from scripts.change_analysis.report import build_report


class FileDashboardTests(unittest.TestCase):
    def test_file_observations(self):
        data = {
            "records": {
                "push:test": {
                    "event_id": "push:test",
                    "event_type": "push",
                    "commit_timestamp": "2027-01-01T00:00:00+09:00",
                    "diff": {
                        "additions": 3,
                        "deletions": 1,
                        "files": [
                            {
                                "path": "app.py",
                                "old_path": None,
                                "additions": 3,
                                "deletions": 1,
                            }
                        ],
                    },
                    "structural_observations": {
                        "app.py": {
                            "language": "python",
                            "status": "success",
                            "common": {
                                "structure": {
                                    "delta": {
                                        "functions": 1,
                                        "classes": 0,
                                        "branches": 1,
                                        "loops": 0,
                                    }
                                },
                                "definitions": {
                                    "functions": {
                                        "added": 1,
                                        "removed": 0,
                                        "modified": 0,
                                    },
                                    "classes": {
                                        "added": 0,
                                        "removed": 0,
                                        "modified": 0,
                                    },
                                },
                            },
                            "language_specific": None,
                        }
                    },
                }
            }
        }

        report = build_report(data)
        self.assertEqual(len(report["files"]), 1)

        item = report["files"][0]
        self.assertEqual(item["path"], "app.py")
        self.assertEqual(item["additions"], 3)
        self.assertEqual(item["deletions"], 1)
        self.assertEqual(item["status"], "success")
        self.assertEqual(
            item["common"]["definitions"]["functions"]["added"], 1
        )

    def test_unobserved_file(self):
        data = {
            "records": {
                "push:test": {
                    "event_id": "push:test",
                    "event_type": "push",
                    "diff": {
                        "additions": 1,
                        "deletions": 0,
                        "files": [{"path": "README.md", "additions": 1, "deletions": 0}],
                    },
                }
            }
        }

        report = build_report(data)
        item = report["files"][0]
        self.assertEqual(item["status"], "unobserved")
        self.assertIsNone(item["common"])


if __name__ == "__main__":
    unittest.main()
