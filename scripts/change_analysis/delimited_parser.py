"""CSV and TSV structural change analysis."""

import csv
import io


def _rows(data: bytes | None, delimiter: str) -> list[list[str]]:
    if data is None:
        return []
    return list(csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), delimiter=delimiter, strict=True))


def analyze(before: bytes | None, after: bytes | None, delimiter: str = ",") -> dict:
    """Compare cells by row and column position."""
    old = _rows(before, delimiter)
    new = _rows(after, delimiter)
    added = removed = modified = 0
    for row_index in range(max(len(old), len(new))):
        old_row = old[row_index] if row_index < len(old) else []
        new_row = new[row_index] if row_index < len(new) else []
        for col_index in range(max(len(old_row), len(new_row))):
            has_old = col_index < len(old_row)
            has_new = col_index < len(new_row)
            if has_new and not has_old:
                added += 1
            elif has_old and not has_new:
                removed += 1
            elif has_old and has_new and old_row[col_index] != new_row[col_index]:
                modified += 1
    return {"added": added, "removed": removed, "modified": modified, "diagnostics": []}
