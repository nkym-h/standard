"""Lightweight structural extraction for scripts and documents."""

import re
from .compare import compare

PATTERNS = {
    "perl": re.compile(r"^\s*sub\s+([A-Za-z_][\w:]*)", re.MULTILINE),
    "powershell": re.compile(r"^\s*function\s+([A-Za-z_][\w-]*)", re.MULTILINE | re.IGNORECASE),
    "markdown": re.compile(r"^#{1,6}\s+(.+)$", re.MULTILINE),
    "asciidoc": re.compile(r"^={1,6}\s+(.+)$", re.MULTILINE),
}


def analyze(before, after, language):
    pattern = PATTERNS[language]

    def elements(data):
        if data is None:
            return []
        return pattern.findall(data.decode("utf-8"))

    result = compare(elements(before), elements(after))
    result["diagnostics"] = []
    return result
