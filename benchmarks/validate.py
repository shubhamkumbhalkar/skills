#!/usr/bin/env python3
"""Validate public benchmark scenario files without running a model."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCENARIOS = Path(__file__).resolve().parent / "scenarios"


def fail(message: str) -> None:
    print(f"ERROR: {message}", file=sys.stderr)
    raise SystemExit(1)


def main() -> None:
    files = sorted(SCENARIOS.glob("*.json"))
    if not files:
        fail("no scenario files found")

    task_ids: set[str] = set()
    scenario_count = 0
    for path in files:
        try:
            payload = json.loads(path.read_text())
        except json.JSONDecodeError as exc:
            fail(f"{path}: invalid JSON: {exc}")
        rows = payload.get("scenarios")
        if not isinstance(rows, list) or not rows:
            fail(f"{path}: scenarios must be a non-empty array")
        for row in rows:
            scenario_count += 1
            task_id = row.get("taskId")
            if not isinstance(task_id, str) or not task_id.strip():
                fail(f"{path}: taskId is required")
            if task_id in task_ids:
                fail(f"duplicate taskId: {task_id}")
            task_ids.add(task_id)

            prompts = row.get("input")
            if not isinstance(prompts, list) or not prompts or not all(isinstance(x, str) and x.strip() for x in prompts):
                fail(f"{task_id}: input must be a non-empty string array")
            if not isinstance(row.get("expectedOutput"), str) or not row["expectedOutput"].strip():
                fail(f"{task_id}: expectedOutput is required")
            strings = row.get("expectedStrings")
            if not isinstance(strings, list) or not strings or len(strings) != len(set(strings)):
                fail(f"{task_id}: expectedStrings must be a non-empty unique array")

            tools = row.get("expectedTools")
            if not isinstance(tools, dict) or not isinstance(tools.get("required"), list) or not isinstance(tools.get("alternatives"), dict):
                fail(f"{task_id}: expectedTools requires required[] and alternatives{{}}")
            metadata = row.get("metadata")
            if not isinstance(metadata, dict) or not metadata.get("category") or not isinstance(metadata.get("useCase"), list):
                fail(f"{task_id}: metadata requires category and useCase[]")

            combined = "\n".join(prompts)
            for reference in re.findall(r"benchmarks/[A-Za-z0-9_./-]+", combined):
                candidate = ROOT / reference.rstrip(".,;:")
                if not candidate.exists():
                    fail(f"{task_id}: fixture does not exist: {reference}")

    print(f"PASS: {scenario_count} scenarios in {len(files)} files, {len(task_ids)} unique task IDs")


if __name__ == "__main__":
    main()
