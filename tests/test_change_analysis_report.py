import unittest
from scripts.change_analysis.report import build_report

class ReportTests(unittest.TestCase):
    def test_push_only(self):
        data = {"records": {"a": {"event_type": "push", "commit_timestamp": "2026-12-31T00:00:00+09:00", "diff": {"additions": 3, "deletions": 1}, "change_assessment": {"score": 6, "level": "small"}}, "b": {"event_type": "pull_request", "diff": {"additions": 100, "deletions": 50}}}}
        report = build_report(data)
        self.assertEqual(report["daily"]["2026-12-31"]["events"], 1)
        self.assertEqual(report["daily"]["2026-12-31"]["additions"], 3)
        self.assertEqual(report["daily"]["2026-12-31"]["deletions"], 1)

if __name__ == "__main__":
    unittest.main()
