#!/usr/bin/env python3
"""Analyze Git change events using Git and the Python standard library."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


SCHEMA_VERSION = 3
ANALYSIS_VERSION = 2
DATA_FILENAME = "change-analysis.json"
_SHA_PATTERN = re.compile(r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")
_ZERO_SHA_PATTERN = re.compile(r"^(?:0{40}|0{64})$")


def _git(repository: Path, *arguments: str, input_data: bytes | None = None) -> bytes:
    result = subprocess.run(
        ["git", "-C", str(repository), *arguments],
        input=input_data,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if result.returncode:
        message = result.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(message or f"Git command failed: {arguments[0]}")
    return result.stdout


def _validate_sha(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not _SHA_PATTERN.fullmatch(value):
        raise ValueError(f"Event is missing a valid {field_name} commit SHA.")
    return value


def _event_identity(
    event_type: str, repository: str | None, identity_parts: list[str]
) -> str:
    identity = json.dumps(
        [event_type, repository, *identity_parts],
        ensure_ascii=True,
        separators=(",", ":"),
    )
    return f"{event_type}:{hashlib.sha256(identity.encode('utf-8')).hexdigest()}"


def _parse_event(
    event_name: str, payload: dict[str, Any]
) -> dict[str, Any]:
    repository_data = payload.get("repository")
    repository_name = (
        repository_data.get("full_name")
        if isinstance(repository_data, dict)
        else None
    )
    if not isinstance(repository_name, str):
        repository_name = None

    if event_name == "push":
        before = _validate_sha(payload.get("before"), "before")
        after = _validate_sha(payload.get("after"), "after")
        if _ZERO_SHA_PATTERN.fullmatch(after):
            raise ValueError("Deleted-branch push events do not contain analyzable changes.")
        ref = payload.get("ref")
        if not isinstance(ref, str) or not ref:
            raise ValueError("Push event is missing its ref.")
        event_type = "push"
        return {
            "event_id": _event_identity(
                event_type, repository_name, [ref, before, after]
            ),
            "event_type": event_type,
            "repository": repository_name,
            "ref": ref,
            "base_sha": before,
            "head_sha": after,
            "merge_commit_sha": None,
            "analysis_version": ANALYSIS_VERSION,
            "comparison": "direct",
            "pull_request_number": None,
        }

    if event_name == "pull_request":
        pull_request = payload.get("pull_request")
        if not isinstance(pull_request, dict):
            raise ValueError("Pull request event is missing pull_request data.")
        if payload.get("action") != "closed" or pull_request.get("merged") is not True:
            raise ValueError("Only merged, closed pull requests are analyzed.")
        number = pull_request.get("number")
        if not isinstance(number, int) or number < 1:
            raise ValueError("Pull request event is missing a valid pull request number.")
        base = pull_request.get("base")
        head = pull_request.get("head")
        if not isinstance(base, dict) or not isinstance(head, dict):
            raise ValueError("Pull request event is missing base or head commit data.")
        base_sha = _validate_sha(base.get("sha"), "pull request base")
        pull_request_head_sha = _validate_sha(head.get("sha"), "pull request head")
        raw_merge_sha = pull_request.get("merge_commit_sha")
        merge_commit_sha = (
            _validate_sha(raw_merge_sha, "pull request merge")
            if raw_merge_sha is not None
            else None
        )
        head_sha = merge_commit_sha or pull_request_head_sha
        base_ref = base.get("ref")
        ref = f"refs/heads/{base_ref}" if isinstance(base_ref, str) else None
        event_type = "pull_request"
        return {
            "event_id": _event_identity(
                event_type,
                repository_name,
                [str(number), base_sha, pull_request_head_sha, merge_commit_sha or ""],
            ),
            "event_type": event_type,
            "repository": repository_name,
            "ref": ref,
            "base_sha": base_sha,
            "head_sha": head_sha,
            "pull_request_head_sha": pull_request_head_sha,
            "merge_commit_sha": merge_commit_sha,
            "analysis_version": ANALYSIS_VERSION,
            "comparison": "direct" if merge_commit_sha else "merge_base",
            "pull_request_number": number,
        }

    raise ValueError(f"Unsupported GitHub event: {event_name}")


def _diff_files(
    repository: Path, base_sha: str, head_sha: str, comparison: str
) -> list[dict[str, Any]]:
    if _ZERO_SHA_PATTERN.fullmatch(base_sha):
        base_sha = _git(
            repository, "hash-object", "-t", "tree", "--stdin", input_data=b""
        ).decode("ascii").strip()

    revision = (
        f"{base_sha}...{head_sha}"
        if comparison == "merge_base"
        else f"{base_sha} {head_sha}"
    )
    output = _git(
        repository,
        "diff",
        "--no-ext-diff",
        "--find-renames",
        "--numstat",
        "-z",
        *revision.split(),
        "--",
    )
    files: list[dict[str, Any]] = []
    entries = output.split(b"\0")
    index = 0
    while index < len(entries):
        entry = entries[index]
        index += 1
        if not entry:
            continue
        fields = entry.split(b"\t", 2)
        if len(fields) != 3:
            raise RuntimeError("Unable to parse Git diff --numstat output.")
        added_raw, deleted_raw, path_raw = fields
        renamed = path_raw == b""
        old_path: str | None = None
        if renamed:
            if index + 1 >= len(entries):
                raise RuntimeError("Git diff rename entry is missing its paths.")
            old_path = os.fsdecode(entries[index])
            path_raw = entries[index + 1]
            index += 2
        binary = added_raw == b"-" or deleted_raw == b"-"
        files.append(
            {
                "path": os.fsdecode(path_raw),
                "old_path": old_path,
                "renamed": renamed,
                "additions": 0 if binary else int(added_raw),
                "deletions": 0 if binary else int(deleted_raw),
                "binary": binary,
            }
        )
    return files


def _read_blob(repository: Path, commit: str, path: str) -> bytes | None:
    object_name = f"{commit}:{path}"
    exists = subprocess.run(
        ["git", "-C", str(repository), "cat-file", "-e", object_name],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    if exists.returncode:
        return None
    return _git(repository, "show", object_name)


def _analyze_python_files(
    repository: Path,
    base_sha: str,
    head_sha: str,
    files: list[dict[str, Any]],
) -> dict[str, Any]:
    files_analyzed = 0
    syntax_errors = 0
    ast_nodes = 0
    functions = 0
    classes = 0
    imports = 0
    decision_points = 0
    diagnostics: list[tuple[str, int | None, str]] = []
    base_functions: dict[str, str] = {}
    head_functions: dict[str, str] = {}
    base_classes: dict[str, str] = {}
    head_classes: dict[str, str] = {}
    decision_nodes = (
        ast.If,
        ast.For,
        ast.AsyncFor,
        ast.While,
        ast.IfExp,
        ast.ExceptHandler,
    )

    def collect_definitions(
        node: ast.AST,
        scope: tuple[str, ...],
        functions_by_name: dict[str, str],
        classes_by_name: dict[str, str],
    ) -> None:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            qualified_name = ".".join((*scope, node.name))
            serialized = ast.dump(node, include_attributes=False)
            if isinstance(node, ast.ClassDef):
                classes_by_name[qualified_name] = serialized
            else:
                functions_by_name[qualified_name] = serialized
            scope = (*scope, node.name)
        for child in ast.iter_child_nodes(node):
            collect_definitions(child, scope, functions_by_name, classes_by_name)

    for changed_file in files:
        path = changed_file["path"]
        old_path = changed_file.get("old_path") or path
        if (
            Path(path).suffix.lower() != ".py"
            and Path(old_path).suffix.lower() != ".py"
        ):
            continue
        files_analyzed += 1

        for side, commit, source_path, functions_by_name, classes_by_name in (
            ("base", base_sha, old_path, base_functions, base_classes),
            ("head", head_sha, path, head_functions, head_classes),
        ):
            if Path(source_path).suffix.lower() != ".py":
                continue
            source_bytes = _read_blob(repository, commit, source_path)
            if source_bytes is None:
                continue
            try:
                source = source_bytes.decode("utf-8")
            except UnicodeDecodeError as error:
                syntax_errors += 1
                diagnostics.append(
                    (source_path, error.start + 1, "Python source is not valid UTF-8.")
                )
                continue

            try:
                tree = ast.parse(source, filename=source_path)
            except SyntaxError as error:
                syntax_errors += 1
                diagnostics.append((source_path, error.lineno, error.msg))
                continue

            collect_definitions(
                tree, (), functions_by_name, classes_by_name
            )
            if side != "head":
                continue
            nodes = list(ast.walk(tree))
            ast_nodes += len(nodes)
            functions += sum(
                isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                for node in nodes
            )
            classes += sum(isinstance(node, ast.ClassDef) for node in nodes)
            imports += sum(
                isinstance(node, (ast.Import, ast.ImportFrom)) for node in nodes
            )
            decision_points += sum(
                isinstance(node, decision_nodes) for node in nodes
            )
            decision_points += sum(
                max(0, len(node.values) - 1)
                for node in nodes
                if isinstance(node, ast.BoolOp)
            )
            decision_points += sum(
                len(node.generators)
                + sum(len(generator.ifs) for generator in node.generators)
                for node in nodes
                if isinstance(
                    node,
                    (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp),
                )
            )
            decision_points += sum(
                len(node.cases) for node in nodes if isinstance(node, ast.Match)
            )

    def compare_definitions(
        before: dict[str, str], after: dict[str, str]
    ) -> dict[str, Any]:
        added_names = sorted(after.keys() - before.keys())
        removed_names = sorted(before.keys() - after.keys())
        modified_names = sorted(
            name
            for name in before.keys() & after.keys()
            if before[name] != after[name]
        )
        return {
            "added": len(added_names),
            "removed": len(removed_names),
            "modified": len(modified_names),
            "added_names": added_names,
            "removed_names": removed_names,
            "modified_names": modified_names,
        }

    changes = {
        "functions": compare_definitions(base_functions, head_functions),
        "classes": compare_definitions(base_classes, head_classes),
    }

    return {
        "files_analyzed": files_analyzed,
        "syntax_errors": syntax_errors,
        "ast_nodes": ast_nodes,
        "functions": functions,
        "classes": classes,
        "imports": imports,
        "decision_points": decision_points,
        "changes": changes,
        "diagnostics": [
            {"path": path, "line": line, "message": message}
            for path, line, message in diagnostics
        ],
    }



def _analyze_languages(repository, base_sha, head_sha, files):
    from scripts.change_analysis.registry import get_parser
    results = {}
    for changed_file in files:
        path = changed_file["path"]
        old_path = changed_file.get("old_path") or path
        selected = get_parser(path) or get_parser(old_path)
        if selected is None:
            continue
        language, parser = selected
        before = None if set(base_sha) == {"0"} else _read_blob(repository, base_sha, old_path)
        after = _read_blob(repository, head_sha, path)
        try:
            metrics = parser(before, after)
        except (ValueError, UnicodeError, SyntaxError, __import__("yaml").YAMLError) as error:
            metrics = {"added": 0, "removed": 0, "modified": 0, "diagnostics": [{"path": path, "message": str(error)}]}
        summary = results.setdefault(language, {"files_analyzed": 0, "parse_errors": 0, "added": 0, "removed": 0, "modified": 0, "diagnostics": []})
        summary["files_analyzed"] += 1
        for key in ("added", "removed", "modified"):
            summary[key] += metrics[key]
        summary["diagnostics"].extend(metrics["diagnostics"])
        summary["parse_errors"] += bool(metrics["diagnostics"])
    return results



def _analyze_unified_ast(repository, base_sha, head_sha, files):
    """Collect language-specific structural observations."""
    from scripts.change_analysis.grammars import EXTENSIONS, GRAMMARS
    from scripts.change_analysis.structural_nodes import NODE_TYPES
    from scripts.change_analysis.unified_ast import compare as compare_ast
    from scripts.change_analysis.definitions import compare as compare_definitions

    results = {}
    for changed_file in files:
        path = changed_file["path"]
        old_path = changed_file.get("old_path") or path
        language = EXTENSIONS.get(Path(path).suffix.lower())
        if language is None:
            language = EXTENSIONS.get(Path(old_path).suffix.lower())
        if language is None:
            continue

        before = None if set(base_sha) == {"0"} else _read_blob(
            repository, base_sha, old_path
        )
        after = _read_blob(repository, head_sha, path)

        grammar = GRAMMARS[language]
        structure = compare_ast(before, after, grammar, NODE_TYPES[language])
        definitions = compare_definitions(before, after, grammar, language)

        status = (
            "success"
            if structure["status"] == "success"
            and definitions["status"] == "success"
            else "failed"
        )

        results[path] = {
            "language": language,
            "status": status,
            "common": {
                "structure": structure if status == "success" else None,
                "definitions": definitions["changes"] if status == "success" else None,
            },
            "language_specific": None,
            "diagnostics": (
                structure.get("before", {}).get("diagnostics", [])
                + structure.get("after", {}).get("diagnostics", [])
                + definitions.get("diagnostics", [])
            ),
        }

    return results

def analyze_event(
    repository: Path, event_name: str, payload: dict[str, Any]
) -> dict[str, Any]:
    """Create a deterministic analysis record for a supported GitHub event."""
    details = _parse_event(event_name, payload)
    files = _diff_files(
        repository,
        details["base_sha"],
        details["head_sha"],
        details["comparison"],
    )
    python_files = [
        path
        for path in files
        if Path(path["path"]).suffix.lower() == ".py"
        or (
            path["old_path"] is not None
            and Path(path["old_path"]).suffix.lower() == ".py"
        )
    ]
    python_ast = _analyze_python_files(
        repository, details["base_sha"], details["head_sha"], files
    )
    record = {
        **details,
        "range": {
            "base": details["base_sha"],
            "head": details["head_sha"],
            "comparison": details["comparison"],
        },
        "diff": {
            "files_changed": len(files),
            "additions": sum(path["additions"] for path in files),
            "deletions": sum(path["deletions"] for path in files),
            "binary_files": sum(path["binary"] for path in files),
            "python_files_changed": len(python_files),
            "files": files,
        },
        "python_ast": python_ast,
        "ast_changes": python_ast["changes"],
        "structural_observations": _analyze_unified_ast(
            repository, details["base_sha"], details["head_sha"], files
        ),
        "language_metrics": _analyze_languages(repository, _git(repository, "merge-base", details["base_sha"], details["head_sha"]).decode("ascii").strip() if details["comparison"] == "merge_base" else details["base_sha"], details["head_sha"], files),
    }
    from scripts.change_analysis.history import commit_timestamp
    record["commit_timestamp"] = commit_timestamp(repository, details["head_sha"])
    return record



def _aggregate_languages(push_records):
    result = {}
    for record in push_records:
        for language, metrics in record.get("language_metrics", {}).items():
            summary = result.setdefault(language, {"files_analyzed": 0, "added": 0, "removed": 0, "modified": 0, "diagnostics": []})
            summary["files_analyzed"] += metrics.get("files_analyzed", 0)
            for key in ("added", "removed", "modified"):
                summary[key] += metrics.get(key, 0)
            summary["diagnostics"].extend(metrics.get("diagnostics", []))
    return result


def _aggregate(records: dict[str, dict[str, Any]]) -> dict[str, Any]:
    push_records = [
        record for record in records.values() if record.get("event_type") == "push"
    ]
    ast_fields = (
        "files_analyzed",
        "syntax_errors",
        "ast_nodes",
        "functions",
        "classes",
        "imports",
        "decision_points",
    )
    return {
        "basis": "push",
        "language_metrics": _aggregate_languages(push_records),
        "push_event_count": len(push_records),
        "pull_request_event_count": sum(
            record.get("event_type") == "pull_request"
            for record in records.values()
        ),
        "files_changed": sum(
            record["diff"]["files_changed"] for record in push_records
        ),
        "additions": sum(record["diff"]["additions"] for record in push_records),
        "deletions": sum(record["diff"]["deletions"] for record in push_records),
        "python_files_changed": sum(
            record["diff"]["python_files_changed"] for record in push_records
        ),
        "python_ast": {
            field: sum(record["python_ast"].get(field, 0) for record in push_records)
            for field in ast_fields
        },
        "ast_changes": {
            symbol_type: {
                metric: sum(
                    record.get("ast_changes", {})
                    .get(symbol_type, {})
                    .get(metric, 0)
                    for record in push_records
                )
                for metric in ("added", "removed", "modified")
            }
            for symbol_type in ("functions", "classes")
        },
    }


def save_record(data_directory: Path, record: dict[str, Any], repository: Path | None = None) -> bool:
    """Upsert one event and its push-only aggregate; return whether data changed."""
    from scripts.change_analysis.history import migrate_records, timeline
    data_directory.mkdir(parents=True, exist_ok=True)
    data_path = data_directory / DATA_FILENAME
    if data_path.exists():
        try:
            data = json.loads(data_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            raise ValueError(f"Unable to read existing analysis data: {error}") from error
        if (
            not isinstance(data, dict)
            or data.get("schema_version") not in (1, 2, SCHEMA_VERSION)
            or not isinstance(data.get("records"), dict)
        ):
            raise ValueError(f"Unsupported analysis data format: {data_path}")
        records = data["records"]
    else:
        records = {}

    records = migrate_records(repository, records)
    record = migrate_records(repository, {record["event_id"]: record})[record["event_id"]]
    records[record["event_id"]] = record
    ordered_records = dict(sorted(records.items()))
    updated = {
        "schema_version": SCHEMA_VERSION,
        "records": ordered_records,
        "aggregate": _aggregate(ordered_records),
        "timeline": timeline(ordered_records),
    }
    serialized = json.dumps(
        updated, ensure_ascii=False, indent=2, sort_keys=True
    ) + "\n"
    if data_path.exists() and data_path.read_text(encoding="utf-8") == serialized:
        return False

    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=data_directory,
            prefix=".change-analysis-",
            delete=False,
        ) as temporary_file:
            temporary_file.write(serialized)
            temporary_path = Path(temporary_file.name)
        os.replace(temporary_path, data_path)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Analyze a GitHub push or merged pull request. JSON is printed to stdout; "
            "persisting data requires the explicit --write option."
        )
    )
    parser.add_argument(
        "--event-name",
        required=True,
        choices=("push", "pull_request"),
        help="GitHub Actions event name",
    )
    parser.add_argument(
        "--event-file",
        required=True,
        type=Path,
        help="path to the GitHub event JSON payload",
    )
    parser.add_argument(
        "--repo",
        type=Path,
        default=Path("."),
        help="Git repository containing the event commits (default: current directory)",
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="upsert the event and aggregate into --data-dir/change-analysis.json",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        help="directory for persisted analysis data; requires --write",
    )
    args = parser.parse_args(argv)
    if args.write and args.data_dir is None:
        parser.error("--write requires --data-dir")
    if args.data_dir is not None and not args.write:
        parser.error("--data-dir requires --write")

    try:
        payload = json.loads(args.event_file.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("GitHub event payload must be a JSON object.")
        record = analyze_event(args.repo, args.event_name, payload)
        if args.event_name == "push":
            from scripts.change_analysis.pr_metadata import resolve_pull_request
            repository_name = record.get("repository")
            token = os.environ.get("GH_TOKEN")
            record["pr_metadata"] = (resolve_pull_request(repository_name, record["head_sha"], token) if repository_name else {"status": "failed", "pull_request": None})
        if args.write:
            save_record(args.data_dir, record, args.repo)
        print(json.dumps(record, ensure_ascii=False, indent=2))
        return 0
    except (OSError, UnicodeError, json.JSONDecodeError, RuntimeError, ValueError) as error:
        print(f"Unable to analyze change event: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
