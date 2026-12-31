"""JSON structural change analysis."""

import json


def _flatten(value, prefix="$"):
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            result.update(_flatten(item, f"{prefix}.{key}"))
        return result
    if isinstance(value, list):
        result = {}
        for index, item in enumerate(value):
            result.update(_flatten(item, f"{prefix}[{index}]"))
        return result
    return {prefix: value}


def analyze(before: bytes | None, after: bytes | None) -> dict:
    """Compare JSON values by structural path."""
    old = _flatten(json.loads(before.decode("utf-8"))) if before is not None else {}
    new = _flatten(json.loads(after.decode("utf-8"))) if after is not None else {}
    old_keys = set(old)
    new_keys = set(new)
    return {
        "added": len(new_keys - old_keys),
        "removed": len(old_keys - new_keys),
        "modified": sum(old[key] != new[key] for key in old_keys & new_keys),
        "diagnostics": [],
    }
