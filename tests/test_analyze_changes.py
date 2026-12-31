import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from scripts.analyze_changes import analyze_event, main, save_record


class ChangeAnalysisTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.root = Path(self.temp_dir.name)
        self.repository = self.root / "repository"
        self.repository.mkdir()
        self._git("init", "-q", "-b", "main")
        self._git("config", "user.name", "Test User")
        self._git("config", "user.email", "test@example.invalid")

    def _git(self, *arguments: str) -> str:
        result = subprocess.run(
            ["git", "-C", str(self.repository), *arguments],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        return result.stdout.strip()

    def _commit(self, message: str) -> str:
        self._git("add", "--all")
        self._git("commit", "-q", "-m", message)
        return self._git("rev-parse", "HEAD")

    def _push_payload(self, before: str, after: str) -> dict[str, object]:
        return {
            "before": before,
            "after": after,
            "ref": "refs/heads/main",
            "repository": {"full_name": "example/project"},
        }

    def _pull_request_payload(
        self,
        base: str,
        head: str,
        *,
        merged: bool = True,
        merge_commit_sha: str | None = None,
    ) -> dict[str, object]:
        return {
            "action": "closed",
            "repository": {"full_name": "example/project"},
            "pull_request": {
                "number": 17,
                "merged": merged,
                "merge_commit_sha": merge_commit_sha,
                "base": {"ref": "main", "sha": base},
                "head": {"sha": head},
            },
        }

    def test_push_record_contains_git_diff_and_python_ast_metrics(self) -> None:
        (self.repository / "app.py").write_text(
            "def existing():\n    return 1\n", encoding="utf-8"
        )
        base = self._commit("base")
        (self.repository / "app.py").write_text(
            "def existing():\n    return 1\n\n"
            "class Added:\n"
            "    def run(self, value):\n"
            "        if value and value > 0:\n"
            "            return value\n"
            "        return 0\n",
            encoding="utf-8",
        )
        head = self._commit("change")

        record = analyze_event(
            self.repository, "push", self._push_payload(base, head)
        )

        self.assertEqual(record["event_type"], "push")
        self.assertEqual(record["diff"]["files_changed"], 1)
        self.assertEqual(record["diff"]["python_files_changed"], 1)
        self.assertGreater(record["diff"]["additions"], 0)
        self.assertEqual(record["python_ast"]["functions"], 2)
        self.assertEqual(record["python_ast"]["classes"], 1)
        self.assertEqual(record["python_ast"]["decision_points"], 2)

    def test_pr_and_push_are_distinct_and_aggregate_counts_only_push(self) -> None:
        (self.repository / "app.py").write_text("value = 1\n", encoding="utf-8")
        base = self._commit("base")
        (self.repository / "app.py").write_text(
            "value = 1\nadded = True\n", encoding="utf-8"
        )
        head = self._commit("change")

        push_record = analyze_event(
            self.repository, "push", self._push_payload(base, head)
        )
        pr_record = analyze_event(
            self.repository,
            "pull_request",
            self._pull_request_payload(base, head),
        )
        data_dir = self.root / "analysis-data"

        self.assertNotEqual(push_record["event_id"], pr_record["event_id"])
        self.assertTrue(save_record(data_dir, pr_record))
        self.assertTrue(save_record(data_dir, push_record))
        self.assertFalse(save_record(data_dir, push_record))

        stored = json.loads((data_dir / "change-analysis.json").read_text("utf-8"))
        self.assertEqual(len(stored["records"]), 2)
        self.assertEqual(stored["aggregate"]["push_event_count"], 1)
        self.assertEqual(stored["aggregate"]["pull_request_event_count"], 1)
        self.assertEqual(
            stored["aggregate"]["additions"], push_record["diff"]["additions"]
        )
        self.assertEqual(
            stored["aggregate"]["files_changed"],
            push_record["diff"]["files_changed"],
        )

    def test_invalid_python_is_reported_without_losing_git_diff(self) -> None:
        (self.repository / "broken.py").write_text(
            "def invalid(:\n    pass\n", encoding="utf-8"
        )
        head = self._commit("invalid source")

        record = analyze_event(
            self.repository,
            "push",
            self._push_payload("0" * 40, head),
        )

        self.assertEqual(record["diff"]["files_changed"], 1)
        self.assertEqual(record["python_ast"]["syntax_errors"], 1)
        self.assertEqual(record["python_ast"]["diagnostics"][0]["path"], "broken.py")

    def test_default_cli_mode_does_not_persist_data(self) -> None:
        (self.repository / "app.py").write_text("value = 1\n", encoding="utf-8")
        head = self._commit("initial")
        event_file = self.root / "event.json"
        event_file.write_text(
            json.dumps(self._push_payload("0" * 40, head)), encoding="utf-8"
        )
        output = io.StringIO()

        with contextlib.redirect_stdout(output):
            result = main(
                [
                    "--event-name",
                    "push",
                    "--event-file",
                    str(event_file),
                    "--repo",
                    str(self.repository),
                ]
            )

        self.assertEqual(result, 0)
        self.assertEqual(json.loads(output.getvalue())["event_type"], "push")
        self.assertFalse((self.root / "change-analysis.json").exists())

    def test_write_mode_persists_analysis_data(self) -> None:
        (self.repository / "app.py").write_text("value = 1\n", encoding="utf-8")
        head = self._commit("initial")
        event_file = self.root / "event.json"
        event_file.write_text(
            json.dumps(self._push_payload("0" * 40, head)), encoding="utf-8"
        )
        data_dir = self.root / "analysis-data"

        result = main(
            [
                "--event-name",
                "push",
                "--event-file",
                str(event_file),
                "--repo",
                str(self.repository),
                "--write",
                "--data-dir",
                str(data_dir),
            ]
        )

        self.assertEqual(result, 0)
        stored = json.loads((data_dir / "change-analysis.json").read_text("utf-8"))
        self.assertEqual(stored["aggregate"]["push_event_count"], 1)

    def test_renamed_file_records_both_paths(self) -> None:
        (self.repository / "before.py").write_text(
            "def unchanged():\n    return 1\n", encoding="utf-8"
        )
        base = self._commit("base")
        (self.repository / "before.py").rename(self.repository / "after.py")
        head = self._commit("rename")

        record = analyze_event(
            self.repository, "push", self._push_payload(base, head)
        )

        self.assertEqual(record["diff"]["files_changed"], 1)
        self.assertEqual(
            record["diff"]["files"][0]["old_path"], "before.py"
        )
        self.assertEqual(record["diff"]["files"][0]["path"], "after.py")
        self.assertTrue(record["diff"]["files"][0]["renamed"])
        self.assertEqual(record["ast_changes"]["functions"]["modified"], 0)

    def test_ast_comparison_counts_added_removed_and_modified_qualified_names(self) -> None:
        (self.repository / "module.py").write_text(
            "def changed():\n    return 1\n\n"
            "def removed():\n    return 0\n\n"
            "class Existing:\n"
            "    pass\n",
            encoding="utf-8",
        )
        base = self._commit("base")
        (self.repository / "module.py").write_text(
            "def changed():\n    return 2\n\n"
            "def added():\n    return 3\n\n"
            "class Existing:\n"
            "    def method(self):\n"
            "        return True\n",
            encoding="utf-8",
        )
        head = self._commit("change definitions")

        record = analyze_event(
            self.repository, "push", self._push_payload(base, head)
        )

        self.assertEqual(
            record["ast_changes"]["functions"],
            {
                "added": 2,
                "removed": 1,
                "modified": 1,
                "added_names": ["Existing.method", "added"],
                "removed_names": ["removed"],
                "modified_names": ["changed"],
            },
        )
        self.assertEqual(
            record["ast_changes"]["classes"]["modified_names"], ["Existing"]
        )
        self.assertEqual(record["analysis_version"], 2)

    def test_squash_merge_uses_merge_commit_as_analysis_head(self) -> None:
        (self.repository / "module.py").write_text(
            "def value():\n    return 1\n", encoding="utf-8"
        )
        base = self._commit("base")
        self._git("switch", "-q", "-c", "feature/change")
        (self.repository / "module.py").write_text(
            "def value():\n    return 2\n", encoding="utf-8"
        )
        pull_request_head = self._commit("feature change")
        self._git("switch", "-q", "main")
        (self.repository / "module.py").write_text(
            "def value():\n    return 2\n", encoding="utf-8"
        )
        merge_commit = self._commit("squash merge")

        record = analyze_event(
            self.repository,
            "pull_request",
            self._pull_request_payload(
                base,
                pull_request_head,
                merge_commit_sha=merge_commit,
            ),
        )

        self.assertEqual(record["merge_commit_sha"], merge_commit)
        self.assertEqual(record["head_sha"], merge_commit)
        self.assertEqual(record["pull_request_head_sha"], pull_request_head)
        self.assertEqual(record["comparison"], "direct")
        self.assertEqual(record["diff"]["files_changed"], 1)
        self.assertEqual(record["ast_changes"]["functions"]["modified"], 1)

    def test_saving_same_event_twice_is_idempotent(self) -> None:
        (self.repository / "module.py").write_text("value = 1\n", encoding="utf-8")
        head = self._commit("initial")
        record = analyze_event(
            self.repository,
            "push",
            self._push_payload("0" * 40, head),
        )
        data_dir = self.root / "analysis-data"

        self.assertTrue(save_record(data_dir, record))
        saved_once = (data_dir / "change-analysis.json").read_bytes()
        self.assertFalse(save_record(data_dir, record))
        self.assertEqual((data_dir / "change-analysis.json").read_bytes(), saved_once)

    def test_unmerged_pull_request_is_rejected(self) -> None:
        (self.repository / "app.py").write_text("value = 1\n", encoding="utf-8")
        base = self._commit("base")
        with self.assertRaisesRegex(ValueError, "Only merged"):
            analyze_event(
                self.repository,
                "pull_request",
                self._pull_request_payload(base, base, merged=False),
            )


if __name__ == "__main__":
    unittest.main()
