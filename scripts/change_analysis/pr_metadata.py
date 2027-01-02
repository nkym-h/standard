"""Resolve merged GitHub pull requests from push commit SHAs."""

import json
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

_SHA = re.compile(r"^[0-9a-f]{40}$|^[0-9a-f]{64}$")
_REPO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


def resolve_pull_request(repository, commit_sha, token):
    """Return PR metadata and lookup status without guessing missing values."""
    if (not isinstance(repository, str) or not _REPO.fullmatch(repository) or any(part in (".", "..") or part.startswith(".") for part in repository.split("/")) or not isinstance(commit_sha, str) or not _SHA.fullmatch(commit_sha)):
        raise ValueError("Invalid repository or commit SHA")

    if not token:
        return {"status": "failed", "pull_request": None}

    url = (
        f"https://api.github.com/repos/{repository}"
        f"/commits/{commit_sha}/pulls?per_page=100"
    )

    request = Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "standard-change-analysis",
        },
    )

    try:
        with urlopen(request, timeout=15) as response:
            items = json.load(response)

        if not isinstance(items, list):
            raise ValueError("Unexpected GitHub API response")

        matches = [
            item for item in items
            if item.get("merged_at")
            and item.get("merge_commit_sha") == commit_sha
        ]

        if len(matches) > 1:
            return {"status": "failed", "pull_request": None}

        if not matches:
            return {"status": "not_found", "pull_request": None}

        item = matches[0]
        return {
            "status": "success",
            "pull_request": {
                "number": item["number"],
                "title": item["title"],
                "source_branch": item["head"]["ref"],
                "target_branch": item["base"]["ref"],
                "merged_at": item["merged_at"],
                "merge_commit_sha": item["merge_commit_sha"],
                "labels": [
                    label["name"] for label in item.get("labels", [])
                ],
            },
        }

    except (HTTPError, URLError, TimeoutError, OSError, ValueError, KeyError, TypeError):
        return {"status": "failed", "pull_request": None}
