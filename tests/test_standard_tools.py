import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.configure_rulesets import (
    RULESETS_DIRECTORY,
    apply_profile,
    load_ruleset,
)
from scripts.sync_standard import build_plan, load_manifest, sync


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]


class StandardSyncTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.root = Path(self.temp_dir.name)

    def test_manifest_has_unique_safe_destinations(self) -> None:
        entries = load_manifest(
            REPOSITORY_ROOT / "config" / "standard-sync-manifest.json"
        )

        self.assertEqual(len(entries), 6)
        self.assertEqual(len({entry["destination"] for entry in entries}), 6)

    def test_dry_run_does_not_create_files(self) -> None:
        entries = [{"source": ".github/copilot-instructions.md", "destination": ".github/copilot-instructions.md"}]
        plan = build_plan(REPOSITORY_ROOT, self.root, entries)
        output = io.StringIO()

        with contextlib.redirect_stdout(output):
            result = sync(plan, apply=False, overwrite=False)

        self.assertEqual(result, 0)
        self.assertFalse((self.root / ".github/copilot-instructions.md").exists())
        self.assertIn("Dry run only", output.getvalue())

    def test_apply_creates_missing_files(self) -> None:
        entries = [{"source": ".github/copilot-instructions.md", "destination": ".github/copilot-instructions.md"}]
        plan = build_plan(REPOSITORY_ROOT, self.root, entries)

        self.assertEqual(sync(plan, apply=True, overwrite=False), 0)
        self.assertEqual(
            (self.root / ".github/copilot-instructions.md").read_bytes(),
            (REPOSITORY_ROOT / ".github/copilot-instructions.md").read_bytes(),
        )

    def test_conflict_prevents_partial_apply_without_overwrite(self) -> None:
        target = self.root / ".github/copilot-instructions.md"
        target.parent.mkdir(parents=True)
        target.write_text("project-specific\n", encoding="utf-8")
        entries = [
            {"source": ".github/copilot-instructions.md", "destination": ".github/copilot-instructions.md"},
            {"source": "README.md", "destination": "README.md"},
        ]
        plan = build_plan(REPOSITORY_ROOT, self.root, entries)
        stderr = io.StringIO()

        with contextlib.redirect_stderr(stderr):
            result = sync(plan, apply=True, overwrite=False)

        self.assertEqual(result, 2)
        self.assertEqual(target.read_text(encoding="utf-8"), "project-specific\n")
        self.assertFalse((self.root / "README.md").exists())
        self.assertIn("--overwrite", stderr.getvalue())

    def test_explicit_overwrite_replaces_conflict(self) -> None:
        target = self.root / ".github/copilot-instructions.md"
        target.parent.mkdir(parents=True)
        target.write_text("project-specific\n", encoding="utf-8")
        entries = [{"source": ".github/copilot-instructions.md", "destination": ".github/copilot-instructions.md"}]
        plan = build_plan(REPOSITORY_ROOT, self.root, entries)

        self.assertEqual(sync(plan, apply=True, overwrite=True), 0)
        self.assertEqual(
            target.read_bytes(),
            (REPOSITORY_ROOT / ".github/copilot-instructions.md").read_bytes(),
        )

    def test_manifest_rejects_path_traversal(self) -> None:
        manifest = self.root / "manifest.json"
        manifest.write_text(
            json.dumps(
                {
                    "version": 1,
                    "files": [
                        {"source": "README.md", "destination": "../outside"}
                    ],
                }
            ),
            encoding="utf-8",
        )

        with self.assertRaises(ValueError):
            load_manifest(manifest)

    def test_manifest_rejects_escaping_source_path(self) -> None:
        manifest = self.root / "manifest.json"
        manifest.write_text(
            json.dumps(
                {
                    "version": 1,
                    "files": [
                        {"source": "../outside", "destination": "copy"}
                    ],
                }
            ),
            encoding="utf-8",
        )

        with self.assertRaises(ValueError):
            load_manifest(manifest)


class RulesetTests(unittest.TestCase):
    def test_free_and_emu_profiles_differ_only_in_approval_count(self) -> None:
        free = load_ruleset(RULESETS_DIRECTORY / "github-free.json")
        emu = load_ruleset(RULESETS_DIRECTORY / "enterprise-cloud-emu.json")
        free_pr = next(rule for rule in free["rules"] if rule["type"] == "pull_request")
        emu_pr = next(rule for rule in emu["rules"] if rule["type"] == "pull_request")

        self.assertEqual(
            free_pr["parameters"]["required_approving_review_count"], 0
        )
        self.assertEqual(
            emu_pr["parameters"]["required_approving_review_count"], 1
        )
        free_pr["parameters"]["required_approving_review_count"] = 1
        self.assertEqual(free, emu)

    def test_ruleset_validation_rejects_missing_branch_condition(self) -> None:
        profile = load_ruleset(RULESETS_DIRECTORY / "github-free.json")
        profile["conditions"]["ref_name"]["include"] = ["refs/heads/release"]

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "ruleset.json"
            path.write_text(json.dumps(profile), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_ruleset(path)

    def test_ruleset_api_dry_run_does_not_create(self) -> None:
        profile = load_ruleset(RULESETS_DIRECTORY / "github-free.json")
        output = io.StringIO()

        with patch(
            "scripts.configure_rulesets._request",
            return_value=[],
        ) as request, contextlib.redirect_stdout(output):
            result = apply_profile(
                "owner/repo",
                profile,
                token="token",
                apply=False,
                update_existing=False,
            )

        self.assertEqual(result, 0)
        request.assert_called_once()
        self.assertEqual(request.call_args.args[0], "GET")
        self.assertIn("Dry run only", output.getvalue())

    def test_apply_creates_only_when_explicitly_requested(self) -> None:
        profile = load_ruleset(RULESETS_DIRECTORY / "github-free.json")

        with patch(
            "scripts.configure_rulesets._request",
            side_effect=[[], {"id": 42}],
        ) as request:
            result = apply_profile(
                "owner/repo",
                profile,
                token="token",
                apply=True,
                update_existing=False,
            )

        self.assertEqual(result, 0)
        self.assertEqual([call.args[0] for call in request.call_args_list], ["GET", "POST"])

    def test_ruleset_diff_requires_explicit_update(self) -> None:
        profile = load_ruleset(RULESETS_DIRECTORY / "github-free.json")
        existing = {**profile, "id": 42, "enforcement": "disabled"}
        output = io.StringIO()
        error = io.StringIO()

        with patch(
            "scripts.configure_rulesets._request",
            side_effect=[[{"id": 42, "name": profile["name"]}], existing],
        ) as request, contextlib.redirect_stdout(output), contextlib.redirect_stderr(error):
            result = apply_profile(
                "owner/repo",
                profile,
                token="token",
                apply=True,
                update_existing=False,
            )

        self.assertEqual(result, 2)
        self.assertEqual(request.call_count, 2)
        self.assertIn("enforcement", output.getvalue())
        self.assertIn("was not changed", error.getvalue())

    def test_update_requires_explicit_flag_and_uses_put(self) -> None:
        profile = load_ruleset(RULESETS_DIRECTORY / "github-free.json")
        existing = {**profile, "id": 42, "enforcement": "disabled"}

        with patch(
            "scripts.configure_rulesets._request",
            side_effect=[
                [{"id": 42, "name": profile["name"]}],
                existing,
                {"id": 42},
            ],
        ) as request:
            result = apply_profile(
                "owner/repo",
                profile,
                token="token",
                apply=True,
                update_existing=True,
            )

        self.assertEqual(result, 0)
        self.assertEqual(
            [call.args[0] for call in request.call_args_list],
            ["GET", "GET", "PUT"],
        )

    def test_matching_ruleset_is_never_written(self) -> None:
        profile = load_ruleset(RULESETS_DIRECTORY / "github-free.json")
        existing = {**profile, "id": 42}

        with patch(
            "scripts.configure_rulesets._request",
            side_effect=[[{"id": 42, "name": profile["name"]}], existing],
        ) as request:
            result = apply_profile(
                "owner/repo",
                profile,
                token="token",
                apply=True,
                update_existing=True,
            )

        self.assertEqual(result, 0)
        self.assertEqual(request.call_count, 2)
        self.assertEqual(request.call_args.args[0], "GET")


class ReusableWorkflowTests(unittest.TestCase):
    def test_caller_uses_read_only_pinned_reusable_workflow(self) -> None:
        caller = (
            REPOSITORY_ROOT
            / "examples"
            / "project"
            / ".github"
            / "workflows"
            / "standard-ci.yml"
        ).read_text(encoding="utf-8")

        self.assertIn("permissions:\n  contents: read", caller)
        self.assertIn("standard-path: tools/standard", caller)
        self.assertIn("uses: nkym-h/standard/.github/workflows/standard-ci.yml@", caller)
        self.assertIn("  validate:\n", caller)
        self.assertIn("@<STANDARD_COMMIT_SHA>", caller)

    def test_reusable_workflow_checks_tests_and_fails_on_failure(self) -> None:
        workflow = (REPOSITORY_ROOT / ".github/workflows/standard-ci.yml").read_text(
            encoding="utf-8"
        )

        self.assertIn("workflow_call:", workflow)
        self.assertIn("python3 -m unittest discover", workflow)
        self.assertIn('git submodule update --init -- "$STANDARD_PATH"', workflow)
        self.assertIn("actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1", workflow)
        self.assertIn("exit 1", workflow)


if __name__ == "__main__":
    unittest.main()
