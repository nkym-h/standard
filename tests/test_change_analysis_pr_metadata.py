"""Tests for GitHub pull request metadata resolution."""

import io
import json
import unittest
from unittest.mock import patch

from scripts.change_analysis.pr_metadata import resolve_pull_request


class PullRequestMetadataTests(unittest.TestCase):
    REPO = "example/project"
    SHA = "a" * 40

    def test_merged_pull_request(self):
        payload = [{
            "number": 22,
            "title": "docs: update",
            "merged_at": "2027-01-01T00:00:00Z",
            "merge_commit_sha": self.SHA,
            "head": {"ref": "docs/update"},
            "base": {"ref": "main"},
            "labels": [{"name": "phase:development"}],
        }]

        with patch(
            "scripts.change_analysis.pr_metadata.urlopen"
        ) as urlopen:
            urlopen.return_value.__enter__.return_value = io.BytesIO(
                json.dumps(payload).encode()
            )
            result = resolve_pull_request(self.REPO, self.SHA, "test-token")

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["pull_request"]["number"], 22)
        self.assertEqual(result["pull_request"]["source_branch"], "docs/update")

    def test_no_matching_pull_request(self):
        with patch(
            "scripts.change_analysis.pr_metadata.urlopen"
        ) as urlopen:
            urlopen.return_value.__enter__.return_value = io.BytesIO(b"[]")
            result = resolve_pull_request(self.REPO, self.SHA, "test-token")

        self.assertEqual(result["status"], "not_found")
        self.assertIsNone(result["pull_request"])

    def test_missing_token(self):
        result = resolve_pull_request(self.REPO, self.SHA, None)
        self.assertEqual(result["status"], "failed")
        self.assertIsNone(result["pull_request"])

    def test_invalid_repository(self):
        with self.assertRaises(ValueError):
            resolve_pull_request("../invalid", self.SHA, "test-token")


    def test_push_metadata_integration(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from scripts.analyze_changes import main
        from scripts.change_analysis.report import build_report
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            event=root/"event.json"
            event.write_text(json.dumps({"before":"a"*40,"after":"b"*40,"ref":"refs/heads/main","repository":{"full_name":"example/project"}}))
            with patch("scripts.analyze_changes.analyze_event",return_value={"event_id":"push:test","event_type":"push","repository":"example/project","head_sha":"b"*40,"commit_timestamp":"2027-01-01T00:00:00Z","diff":{"files_changed":1,"additions":10,"deletions":2,"files":[]}}), patch("scripts.change_analysis.pr_metadata.resolve_pull_request",return_value={"status":"success","pull_request":{"number":22,"title":"docs: update","source_branch":"docs/update","target_branch":"main","merged_at":"2027-01-01T00:00:00Z","merge_commit_sha":"b"*40,"labels":[]}}):
                with patch("sys.stdout",new_callable=io.StringIO):
                    result=main(["--event-name","push","--event-file",str(event),"--repo",str(root)])
            self.assertEqual(result,0)


if __name__ == "__main__":
    unittest.main()
