"""Single-repository change analysis reporting."""

from collections import defaultdict


def build_report(data):
    daily = defaultdict(lambda: {"events": 0, "additions": 0, "deletions": 0, "score_total": 0})
    monthly = defaultdict(lambda: {"events": 0, "additions": 0, "deletions": 0, "score_total": 0})
    levels = {name: 0 for name in ("none", "small", "medium", "large", "unknown")}
    for record in data.get("records", {}).values():
        if record.get("event_type") != "push":
            continue
        timestamp = record.get("commit_timestamp")
        day = timestamp[:10] if timestamp else "unknown"
        month = timestamp[:7] if timestamp else "unknown"
        diff = record.get("diff", {})
        assessment = record.get("change_assessment", {})
        score = assessment.get("score")
        levels[assessment.get("level", "unknown")] = levels.get(assessment.get("level", "unknown"), 0) + 1
        for key, bucket in ((day, daily), (month, monthly)):
            item = bucket[key]
            item["events"] += 1
            item["additions"] += diff.get("additions", 0)
            item["deletions"] += diff.get("deletions", 0)
            if isinstance(score, (int, float)):
                item["score_total"] += score
    return {"daily": dict(sorted(daily.items())), "monthly": dict(sorted(monthly.items())), "score_distribution": levels}
