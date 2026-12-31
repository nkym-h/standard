import unittest

from scripts.change_analysis.scoring import assess


class ChangeAssessmentTests(unittest.TestCase):
    def test_zero_change(self):
        result = assess({
            "diff": {"additions": 0, "deletions": 0, "files_changed": 0}
        })
        self.assertEqual(result["score"], 0)
        self.assertEqual(result["level"], "none")
        self.assertFalse(result["insufficient_change_candidate"])

    def test_small_change(self):
        result = assess({
            "diff": {"additions": 1, "deletions": 0, "files_changed": 1}
        })
        self.assertEqual(result["score"], 3)
        self.assertEqual(result["level"], "small")
        self.assertTrue(result["insufficient_change_candidate"])

    def test_large_change_is_capped(self):
        result = assess({
            "diff": {"additions": 1000, "deletions": 500, "files_changed": 20},
            "ast_changes": {
                "functions": {"added": 10, "removed": 10, "modified": 10}
            },
            "language_metrics": {
                "javascript": {"added": 100, "removed": 50, "modified": 50}
            },
        })
        self.assertEqual(result["score"], 100)
        self.assertEqual(result["level"], "large")

    def test_legacy_record_without_phase2_metrics(self):
        result = assess({
            "diff": {"additions": 5, "deletions": 2, "files_changed": 1}
        })
        self.assertEqual(result["score"], 9)


if __name__ == "__main__":
    unittest.main()
