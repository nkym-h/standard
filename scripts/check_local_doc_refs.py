#!/usr/bin/env python3
"""Check local include and image references in AsciiDoc files."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit


REFERENCE_PATTERN = re.compile(
    r"^[ \t]*(?:include|image)::([^\[\]\r\n]+)\[",
    re.MULTILINE,
)
ATTRIBUTE_PATTERN = re.compile(r"\{[^{}]+\}")


def find_missing_references(directory: Path) -> list[tuple[Path, str]]:
    """Return missing local references from AsciiDoc files below directory."""
    missing: list[tuple[Path, str]] = []
    adoc_files = sorted(
        path for path in directory.rglob("*.adoc") if path.is_file()
    )

    for source in adoc_files:
        content = source.read_text(encoding="utf-8")
        for match in REFERENCE_PATTERN.finditer(_without_ignored_blocks(content)):
            target = match.group(1).strip()
            scheme = urlsplit(target).scheme.lower()
            if scheme in {"http", "https"} or ATTRIBUTE_PATTERN.search(target):
                continue

            target_path = Path(target)
            if not (source.parent / target_path).is_file():
                missing.append((source, target))

    return missing


def _without_ignored_blocks(content: str) -> str:
    """Remove AsciiDoc comments, literal blocks, and listing blocks."""
    visible_lines: list[str] = []
    block_delimiter: str | None = None

    for line in content.splitlines():
        stripped = line.strip()
        if block_delimiter is not None:
            if stripped == block_delimiter:
                block_delimiter = None
            continue

        if stripped in {"////", "----", "...."}:
            block_delimiter = stripped
            continue
        if stripped.startswith("//"):
            continue
        visible_lines.append(line)

    return "\n".join(visible_lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check local include:: and image:: references in AsciiDoc files."
    )
    parser.add_argument(
        "directory",
        nargs="?",
        type=Path,
        default=Path("docs"),
        help="directory to scan (default: docs/)",
    )
    args = parser.parse_args(argv)

    if not args.directory.is_dir():
        print(f"Not a directory: {args.directory}", file=sys.stderr)
        return 2

    try:
        missing = find_missing_references(args.directory)
    except (OSError, UnicodeError) as error:
        print(f"Unable to inspect documentation: {error}", file=sys.stderr)
        return 2

    if not missing:
        if not any(
            path.is_file() for path in args.directory.rglob("*.adoc")
        ):
            print(f"No .adoc files found in {args.directory}; nothing to check.")
        else:
            print(f"No missing local references found in {args.directory}.")
        return 0

    for source, target in missing:
        print(f"{source}: missing reference: {target}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
