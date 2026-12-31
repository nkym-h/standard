"""Git-backed change analysis history utilities."""

from datetime import datetime
import subprocess


def commit_timestamp(repository, sha):
    result = subprocess.run(["git", "-C", str(repository), "show", "-s", "--format=%cI", sha], capture_output=True, text=True, check=True)
    return result.stdout.strip()


def timeline(records):
    items = []
    for record in records.values():
        if record.get("event_type") != "push":
            continue
        items.append({"event_id": record["event_id"], "timestamp": record.get("commit_timestamp"), "score": record.get("change_assessment", {}).get("score"), "additions": record["diff"]["additions"], "deletions": record["diff"]["deletions"]})
    return sorted(items, key=lambda item: (item["timestamp"] is None, item["timestamp"] or "", item["event_id"]))


def migrate_records(repository, records):
    """Upgrade legacy records without discarding existing metrics."""
    from scripts.change_analysis.scoring import assess
    result = {}
    for event_id, original in records.items():
        record = dict(original)
        if not record.get("commit_timestamp"):
            sha = record.get("head_sha")
            record["commit_timestamp"] = commit_timestamp(repository, sha) if sha else None
        record.setdefault("language_metrics", {})
        record.setdefault("change_assessment", assess(record))
        result[event_id] = record
    return result
