"""Verify JSON v3 migration and observation states."""

import json
import tempfile
import unittest
from pathlib import Path

from scripts.analyze_changes import save_record
from scripts.change_analysis.report import build_report


class UnifiedAstMigrationTests(unittest.TestCase):
    def test_legacy_record_remains_unobserved(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            record = {
                "event_id": "push:legacy",
                "event_type": "push",
                "diff": {
                    "files_changed": 1,
                    "additions": 2,
                    "deletions": 1,
                    "python_files_changed": 0,
                },
                "python_ast": {},
                "change_assessment": {"score": 5},
            }
            legacy = {
                "schema_version": 2,
                "records": {record["event_id"]: record},
            }
            path = root / "change-analysis.json"
            path.write_text(json.dumps(legacy), encoding="utf-8")

            save_record(root, record)
            result = json.loads(path.read_text(encoding="utf-8"))

            self.assertEqual(result["schema_version"], 3)
            self.assertNotIn(
                "change_assessment",
                result["records"]["push:legacy"],
            )
            report = build_report(result)
            self.assertEqual(report["structural"]["unobserved"], 1)

    def test_failed_observation_is_not_aggregated(self):
        data = {
            "records": {
                "push:failed": {
                    "event_type": "push",
                    "diff": {"additions": 1, "deletions": 0},
                    "structural_observations": {
                        "broken.py": {
                            "language": "python",
                            "status": "failed",
                            "common": {
                                "structure": None,
                                "definitions": None,
                            },
                            "diagnostics": [{"message": "AST analysis failed"}],
                        }
                    },
                }
            }
        }
        report = build_report(data)
        self.assertEqual(report["structural"]["failed"], 1)
        self.assertEqual(report["structural"]["common"], {})


if __name__ == "__main__":
    unittest.main()
