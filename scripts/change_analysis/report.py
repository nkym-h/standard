"""Single-repository change observation reporting."""

from collections import defaultdict

from .file_types import identify
from .work_classification import classify


def build_report(data):
    daily = defaultdict(lambda: {"events": 0, "additions": 0, "deletions": 0})
    monthly = defaultdict(lambda: {"events": 0, "additions": 0, "deletions": 0})
    languages = defaultdict(
        lambda: {"files_analyzed": 0, "added": 0, "removed": 0, "modified": 0}
    )

    for record in data.get("records", {}).values():
        if record.get("event_type") != "push":
            continue

        timestamp = record.get("commit_timestamp")
        day = timestamp[:10] if timestamp else "unknown"
        month = timestamp[:7] if timestamp else "unknown"
        diff = record.get("diff", {})

        for key, bucket in ((day, daily), (month, monthly)):
            item = bucket[key]
            item["events"] += 1
            item["additions"] += diff.get("additions", 0)
            item["deletions"] += diff.get("deletions", 0)

        for language, metrics in record.get("language_metrics", {}).items():
            summary = languages[language]
            for field in summary:
                summary[field] += metrics.get(field, 0)


    structural = {
        "success": 0,
        "failed": 0,
        "unsupported": 0,
        "unobserved": 0,
        "common": {},
        "definitions": {
            "functions": {"added": 0, "removed": 0, "modified": 0},
            "classes": {"added": 0, "removed": 0, "modified": 0},
        },
        "languages": {},
    }

    for record in data.get("records", {}).values():
        if record.get("event_type") != "push":
            continue

        if "structural_observations" not in record:
            structural["unobserved"] += 1
            continue

        for observation in record["structural_observations"].values():
            status = observation.get("status", "unsupported")
            structural[status] = structural.get(status, 0) + 1

            if status != "success":
                continue

            language = observation["language"]
            common = observation["common"]
            delta = common["structure"]["delta"]

            language_summary = structural["languages"].setdefault(
                language,
                {
                    "common": {},
                    "definitions": {
                        "functions": {"added": 0, "removed": 0, "modified": 0},
                        "classes": {"added": 0, "removed": 0, "modified": 0},
                    },
                    "language_specific": {},
                },
            )

            for category in ("functions", "classes"):
                changes = common["definitions"][category]
                for metric in ("added", "removed", "modified"):
                    value = changes[metric]
                    structural["definitions"][category][metric] += value
                    language_summary["definitions"][category][metric] += value

            for metric, value in delta.items():
                structural["common"][metric] = (
                    structural["common"].get(metric, 0) + value
                )
                language_summary["common"][metric] = (
                    language_summary["common"].get(metric, 0) + value
                )


    file_observations = []

    for record in data.get("records", {}).values():
        if record.get("event_type") != "push":
            continue

        observations = record.get("structural_observations", {})

        for changed_file in record.get("diff", {}).get("files", []):
            path = changed_file["path"]
            observation = observations.get(path)

            file_observations.append({
                "event_id": record.get("event_id"),
                "timestamp": record.get("commit_timestamp"),
                "path": path,
                "old_path": changed_file.get("old_path"),
                "additions": changed_file.get("additions", 0),
                "deletions": changed_file.get("deletions", 0),
                "language": observation.get("language") if observation else identify(path),
                "status": observation.get("status") if observation else "unobserved",
                "common": observation.get("common") if observation else None,
                "language_specific": (
                    observation.get("language_specific") if observation else None
                ),
            })

    file_observations.sort(
        key=lambda item: (
            item["timestamp"] is None,
            item["timestamp"] or "",
            item["event_id"] or "",
            item["path"],
        )
    )


    pull_requests = []
    for record in data.get("records", {}).values():
        if record.get("event_type") != "push":
            continue
        metadata = record.get("pr_metadata") or {}
        pr = metadata.get("pull_request") or {}
        classification = classify(pr)
        diff = record.get("diff") or {}
        pull_requests.append({"event_id": record.get("event_id"), "timestamp": record.get("commit_timestamp"), "status": metadata.get("status", "unobserved"), "number": pr.get("number"), "title": pr.get("title"), "source_branch": pr.get("source_branch"), "target_branch": pr.get("target_branch"), "merged_at": pr.get("merged_at"), "merge_commit_sha": pr.get("merge_commit_sha"), "labels": pr.get("labels", []), **classification, "files_changed": diff.get("files_changed", 0), "additions": diff.get("additions", 0), "deletions": diff.get("deletions", 0)})
    pull_requests.sort(key=lambda item: (item["timestamp"] is None, item["timestamp"] or "", item["event_id"] or ""))

    def summarize_by(field):
        result = {}
        for item in pull_requests:
            key = item.get(field) or "unclassified"
            bucket = result.setdefault(key, {"events": 0, "files_changed": 0, "additions": 0, "deletions": 0})
            bucket["events"] += 1
            for metric in ("files_changed", "additions", "deletions"):
                bucket[metric] += item[metric]
        return dict(sorted(result.items()))

    return {
        "daily": dict(sorted(daily.items())),
        "monthly": dict(sorted(monthly.items())),
        "languages": dict(sorted(languages.items())),
        "structural": structural,
        "files": file_observations,
        "pull_requests": pull_requests,
        "development_phases": summarize_by("development_phase"),
        "release_stages": summarize_by("release_stage"),
        "work_types": summarize_by("work_type"),
    }
