#!/usr/bin/env python3
"""Print a read-only public adoption snapshot for this repository."""

from __future__ import annotations

import datetime as dt
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

REPOSITORY_API = "https://api.github.com/repos/shubhamkumbhalkar/skills"
ROOT = Path(__file__).resolve().parents[1]


def read_json(url: str) -> dict:
    headers = {"User-Agent": "skills-adoption-snapshot/1.0"}
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.load(response)


def main() -> None:
    skill_count = sum(1 for _ in ROOT.glob("**/SKILL.md"))
    try:
        repository = read_json(REPOSITORY_API)
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as exc:
        cached_files = sorted((ROOT / "adoption" / "snapshots").glob("*.json"), reverse=True)
        if not cached_files:
            raise
        snapshot = json.loads(cached_files[0].read_text())
        snapshot["source"] = f"cached snapshot {cached_files[0].name}"
        snapshot["cache_reason"] = str(exc)
        snapshot["current_local_skill_count"] = skill_count
        print(f"WARNING: GitHub API unavailable, using {cached_files[0]}", file=sys.stderr)
        print(json.dumps(snapshot, indent=2))
        return
    snapshot = {
        "captured_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "repository": repository.get("html_url", ""),
        "default_branch": repository.get("default_branch", ""),
        "public_stats": {
            "stars": repository.get("stargazers_count", 0),
            "forks": repository.get("forks_count", 0),
            "watchers": repository.get("subscribers_count", repository.get("watchers_count", 0)),
            "open_issues": repository.get("open_issues_count", 0),
            "last_push": repository.get("pushed_at", ""),
        },
        "local_skill_count": skill_count,
        "note": "Public counts show repository attention, not proven engineering impact.",
    }
    print(json.dumps(snapshot, indent=2))


if __name__ == "__main__":
    main()
