#!/usr/bin/env python3
"""Safely synchronize standard-owned GitHub files to another repository."""

from __future__ import annotations

import argparse
import difflib
import json
import sys
from pathlib import Path
from typing import Any


DEFAULT_MANIFEST = (
    Path(__file__).resolve().parents[1]
    / "config"
    / "standard-sync-manifest.json"
)


def load_manifest(path: Path) -> list[dict[str, str]]:
    """Load and validate the source/destination file manifest."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("version") != 1:
        raise ValueError(f"Unsupported manifest format: {path}")
    files = data.get("files")
    if not isinstance(files, list) or not files:
        raise ValueError("Manifest must contain a non-empty 'files' list.")

    entries: list[dict[str, str]] = []
    destinations: set[str] = set()
    for entry in files:
        if (
            not isinstance(entry, dict)
            or not isinstance(entry.get("source"), str)
            or not isinstance(entry.get("destination"), str)
        ):
            raise ValueError("Each manifest file needs source and destination paths.")
        source = Path(entry["source"])
        destination = Path(entry["destination"])
        if source.is_absolute() or ".." in source.parts:
            raise ValueError(f"Unsafe source path: {source}")
        if destination.is_absolute() or ".." in destination.parts:
            raise ValueError(f"Unsafe destination path: {destination}")
        normalized_destination = destination.as_posix()
        if normalized_destination in destinations:
            raise ValueError(f"Duplicate destination path: {normalized_destination}")
        destinations.add(normalized_destination)
        entries.append(
            {
                "source": entry["source"],
                "destination": normalized_destination,
            }
        )
    return entries


def _resolve_inside(root: Path, relative_path: str) -> Path:
    path = (root / relative_path).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError(f"Path escapes repository root: {relative_path}")
    return path


def build_plan(
    source_root: Path, target_root: Path, entries: list[dict[str, str]]
) -> list[dict[str, Any]]:
    """Compare every managed file without changing the target repository."""
    plan: list[dict[str, Any]] = []
    for entry in entries:
        source = _resolve_inside(source_root, entry["source"])
        target = _resolve_inside(target_root, entry["destination"])
        if not source.is_file():
            raise FileNotFoundError(f"Standard source file not found: {source}")
        source_bytes = source.read_bytes()
        if not target.exists():
            state = "create"
            target_bytes = b""
        elif not target.is_file():
            raise ValueError(f"Target is not a regular file: {target}")
        else:
            target_bytes = target.read_bytes()
            state = "unchanged" if source_bytes == target_bytes else "conflict"
        plan.append(
            {
                "source": source,
                "target": target,
                "state": state,
                "source_bytes": source_bytes,
                "target_bytes": target_bytes,
            }
        )
    return plan


def _print_diff(entry: dict[str, Any]) -> None:
    source_lines = entry["source_bytes"].decode("utf-8", errors="replace").splitlines(
        keepends=True
    )
    target_lines = entry["target_bytes"].decode("utf-8", errors="replace").splitlines(
        keepends=True
    )
    diff = difflib.unified_diff(
        target_lines,
        source_lines,
        fromfile=str(entry["target"]),
        tofile=str(entry["source"]),
    )
    sys.stdout.writelines(diff)


def sync(
    plan: list[dict[str, Any]], *, apply: bool, overwrite: bool
) -> int:
    """Print a plan or apply it, refusing all conflicting writes by default."""
    conflicts = [entry for entry in plan if entry["state"] == "conflict"]
    for entry in plan:
        print(f"{entry['state']}: {entry['target']}")
        if entry["state"] == "conflict":
            _print_diff(entry)

    if not apply:
        print("Dry run only; no files were changed.")
        return 0
    if conflicts and not overwrite:
        print(
            "Conflicting files were not changed. Review the diff, merge manually, "
            "or explicitly pass --overwrite.",
            file=sys.stderr,
        )
        return 2

    for entry in plan:
        if entry["state"] == "unchanged":
            continue
        target: Path = entry["target"]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(entry["source_bytes"])
        print(f"written: {target}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Preview standard-owned GitHub files (default) or apply the sync. "
            "Existing differing files are never overwritten without --overwrite."
        )
    )
    parser.add_argument(
        "--target",
        type=Path,
        default=Path("."),
        help="target repository root (default: current directory)",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=DEFAULT_MANIFEST,
        help="sync manifest (default: this checkout's standard manifest)",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="preview only (default)")
    mode.add_argument("--apply", action="store_true", help="create missing files")
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="also replace differing files (requires --apply)",
    )
    args = parser.parse_args(argv)
    if args.overwrite and not args.apply:
        parser.error("--overwrite requires --apply")

    try:
        source_root = DEFAULT_MANIFEST.parents[1]
        entries = load_manifest(args.manifest)
        plan = build_plan(source_root, args.target, entries)
        return sync(plan, apply=args.apply, overwrite=args.overwrite)
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as error:
        print(f"Unable to synchronize standard files: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
