#!/usr/bin/env python3
"""Inspect or explicitly apply a standard GitHub branch ruleset profile."""

from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


RULESETS_DIRECTORY = Path(__file__).resolve().parents[1] / "config" / "rulesets"
API_VERSION = "2022-11-28"
API_ROOT = "https://api.github.com"


def load_ruleset(path: Path) -> dict[str, Any]:
    """Load a ruleset document and reject malformed protection profiles."""
    document = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(document, dict):
        raise ValueError("Ruleset definition must be a JSON object.")
    if (
        document.get("target") != "branch"
        or document.get("enforcement") != "active"
        or document.get("name") != "main-protection"
    ):
        raise ValueError("Ruleset must actively protect the main branch.")
    conditions = document.get("conditions")
    if not isinstance(conditions, dict):
        raise ValueError("Ruleset must contain branch name conditions.")
    ref_name = conditions.get("ref_name")
    if not isinstance(ref_name, dict):
        raise ValueError("Ruleset must contain branch name conditions.")
    branch_names = ref_name.get("include")
    if branch_names != ["refs/heads/main"]:
        raise ValueError("Ruleset must target only refs/heads/main.")
    rules = document.get("rules")
    if not isinstance(rules, list) or not all(
        isinstance(rule, dict) for rule in rules
    ):
        raise ValueError("Ruleset must contain a rules list.")
    rule_types = {rule.get("type") for rule in rules}
    if not {
        "deletion",
        "non_fast_forward",
        "required_linear_history",
        "pull_request",
        "required_status_checks",
    }.issubset(rule_types):
        raise ValueError("Ruleset is missing a required protection rule.")
    pr_rule = next(rule for rule in rules if rule.get("type") == "pull_request")
    pr_parameters = pr_rule.get("parameters", {})
    if not isinstance(pr_parameters, dict):
        raise ValueError("Pull request rule parameters must be an object.")
    if pr_parameters.get("allowed_merge_methods") != ["squash"]:
        raise ValueError("Ruleset must allow Squash Merge only.")
    approvals = pr_parameters.get("required_approving_review_count")
    if type(approvals) is not int or approvals not in {0, 1}:
        raise ValueError("Ruleset approval count must be 0 (Free) or 1 (EMU).")
    status_rule = next(
        rule for rule in rules if rule.get("type") == "required_status_checks"
    )
    status_parameters = status_rule.get("parameters", {})
    if not isinstance(status_parameters, dict):
        raise ValueError("Status check rule parameters must be an object.")
    required_checks = status_parameters.get("required_status_checks", [])
    if not isinstance(required_checks, list):
        raise ValueError("Required status checks must be a list.")
    contexts = {
        item.get("context")
        for item in required_checks
        if isinstance(item, dict)
    }
    if "validate" not in contexts:
        raise ValueError("Ruleset must require the 'validate' CI status check.")
    return document


def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2)


def _request(
    method: str, url: str, token: str, payload: dict[str, Any] | None = None
) -> Any:
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": API_VERSION,
    }
    body = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(payload).encode("utf-8")
    request = Request(url, data=body, headers=headers, method=method)
    with urlopen(request, timeout=30) as response:
        if response.status == 204:
            return None
        return json.load(response)


def _profile_match(existing: dict[str, Any], expected: dict[str, Any]) -> bool:
    return all(existing.get(key) == value for key, value in expected.items())


def _render_diff(existing: dict[str, Any], expected: dict[str, Any]) -> None:
    diff = difflib.unified_diff(
        _canonical(existing).splitlines(keepends=True),
        _canonical(expected).splitlines(keepends=True),
        fromfile="GitHub Ruleset",
        tofile="standard profile",
    )
    sys.stdout.writelines(diff)


def apply_profile(
    repository: str,
    expected: dict[str, Any],
    *,
    token: str,
    apply: bool,
    update_existing: bool,
) -> int:
    """Compare the named ruleset and only create/update with explicit approval."""
    endpoint = f"{API_ROOT}/repos/{repository}/rulesets"
    rulesets = _request("GET", endpoint, token)
    if not isinstance(rulesets, list):
        raise ValueError("GitHub API returned an invalid rulesets list.")
    existing = next(
        (item for item in rulesets if item.get("name") == expected["name"]),
        None,
    )

    if existing is None:
        print(f"would create: {expected['name']} for {repository}")
        if not apply:
            print("Dry run only; GitHub settings were not changed.")
            return 0
        _request("POST", endpoint, token, expected)
        print(f"created: {expected['name']}")
        return 0

    ruleset_id = existing.get("id")
    if not isinstance(ruleset_id, int):
        raise ValueError("Existing Ruleset has no valid numeric id.")
    existing = _request("GET", f"{endpoint}/{ruleset_id}", token)
    if not isinstance(existing, dict):
        raise ValueError("GitHub API returned an invalid Ruleset document.")

    if _profile_match(existing, expected):
        print(f"matches: {expected['name']} (id {existing.get('id')})")
        return 0

    _render_diff(existing, expected)
    if not apply:
        print(
            "Ruleset differs. Dry run only; no GitHub settings were changed.",
            file=sys.stderr,
        )
        return 1
    if not update_existing:
        print(
            "Existing Ruleset was not changed. Review the diff and pass "
            "--update-existing only when the change is approved.",
            file=sys.stderr,
        )
        return 2

    _request("PUT", f"{endpoint}/{ruleset_id}", token, expected)
    print(f"updated: {expected['name']} (id {ruleset_id})")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Dry-run a GitHub Ruleset profile; --apply creates missing settings, "
            "and --update-existing is required before replacing a differing Ruleset."
        )
    )
    parser.add_argument("--repository", required=True, help="owner/repository")
    parser.add_argument(
        "--profile",
        required=True,
        choices=("github-free", "enterprise-cloud-emu"),
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true", help="create a missing ruleset")
    mode.add_argument(
        "--dry-run",
        action="store_true",
        help="only inspect and show differences (default)",
    )
    parser.add_argument(
        "--update-existing",
        action="store_true",
        help="explicitly allow updating a differing named ruleset; requires --apply",
    )
    args = parser.parse_args(argv)
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", args.repository):
        parser.error("--repository must use owner/repository format")
    if args.update_existing and not args.apply:
        parser.error("--update-existing requires --apply")

    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        print(
            "Set GH_TOKEN or GITHUB_TOKEN with Rulesets read access "
            "(and write access only when applying).",
            file=sys.stderr,
        )
        return 2
    try:
        expected = load_ruleset(RULESETS_DIRECTORY / f"{args.profile}.json")
        return apply_profile(
            args.repository,
            expected,
            token=token,
            apply=args.apply,
            update_existing=args.update_existing,
        )
    except (OSError, UnicodeError, json.JSONDecodeError, HTTPError, URLError, ValueError) as error:
        print(f"Unable to inspect or apply Ruleset: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
