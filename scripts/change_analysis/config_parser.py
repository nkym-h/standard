"""TOML and HCL structural comparison."""

import tomllib
import hcl2
from .json_parser import _flatten


def analyze(before, after, language):
    def values(data):
        if data is None:
            return {}
        if language == "toml":
            return _flatten(tomllib.loads(data.decode("utf-8")))
        return _flatten(hcl2.loads(data.decode("utf-8")))

    old = values(before)
    new = values(after)
    a, b = set(old), set(new)
    return {
        "added": len(b - a),
        "removed": len(a - b),
        "modified": sum(old[k] != new[k] for k in a & b),
        "diagnostics": [],
    }
