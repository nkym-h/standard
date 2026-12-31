"""Single-repository change observation reporting."""

from collections import defaultdict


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

    return {
        "daily": dict(sorted(daily.items())),
        "monthly": dict(sorted(monthly.items())),
        "languages": dict(sorted(languages.items())),
        "structural": structural,
    }
