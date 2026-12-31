import unittest
from scripts.change_analysis.history import timeline

class HistoryTests(unittest.TestCase):
    def test_timeline_push_only(self):
        records = {"a": {"event_id": "a", "event_type": "push", "commit_timestamp": "2026-01-01T00:00:00+00:00", "diff": {"additions": 2, "deletions": 1}, "change_assessment": {"score": 5}}, "b": {"event_id": "b", "event_type": "pull_request", "commit_timestamp": "2026-01-02T00:00:00+00:00", "diff": {"additions": 5, "deletions": 0}}}
        result = timeline(records)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["additions"], 2)

if __name__ == "__main__":
    unittest.main()
