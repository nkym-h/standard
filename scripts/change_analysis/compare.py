"""Structural comparison helpers for change analysis."""

from collections import Counter


def compare(before: list[str], after: list[str]) -> dict[str, int]:
    """Compare normalized structural elements as multisets."""
    old = Counter(before)
    new = Counter(after)
    return {
        "added": sum((new - old).values()),
        "removed": sum((old - new).values()),
        "modified": 0,
    }
