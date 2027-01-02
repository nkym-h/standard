"""Classify development phases and release stages from explicit PR metadata."""

PHASES = {"design", "implementation", "unit-test", "integration-test", "system-test", "maintenance"}
WORK_TYPES = {"feature", "bugfix", "refactor", "documentation"}
STAGES = {"Developer": "development", "Release": "evaluation", "Main": "production", "main": "production"}


def _label_value(labels, prefix, allowed):
    values = {label[len(prefix):] for label in labels if isinstance(label, str) and label.startswith(prefix) and label[len(prefix):] in allowed}
    return next(iter(values)) if len(values) == 1 else None


def classify(pr):
    if not isinstance(pr, dict):
        return {"development_phase": None, "work_type": None, "release_stage": None}
    labels = pr.get("labels") or []
    if not isinstance(labels, list):
        labels = []
    return {"development_phase": _label_value(labels, "phase:", PHASES), "work_type": _label_value(labels, "type:", WORK_TYPES), "release_stage": STAGES.get(pr.get("target_branch"))}
