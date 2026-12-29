#!/usr/bin/env python3
"""Print a concise walkthrough from checked-in benchmark evidence."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "examples/evidence-traced-threat-model/fixture/system.yaml"
RESULTS = ROOT / "benchmarks/results/evidence-traced-threat-model/2026-12-29"


def heading(title: str) -> None:
    print(f"\n{'=' * 72}\n{title}\n{'=' * 72}")


def main() -> None:
    required = [
        FIXTURE,
        RESULTS / "scores.json",
        RESULTS / "baseline/attempt-1.md",
        RESULTS / "skill/attempt-1.md",
    ]
    missing = [str(path.relative_to(ROOT)) for path in required if not path.exists()]
    if missing:
        raise SystemExit(f"missing demo files: {', '.join(missing)}")

    payload = json.loads((RESULTS / "scores.json").read_text())
    baseline = [row["score"]["total"] for row in payload["runs"] if row["condition"] == "baseline"]
    skill = [row["score"]["total"] for row in payload["runs"] if row["condition"] == "skill"]
    baseline_text = (RESULTS / "baseline/attempt-1.md").read_text()
    skill_text = (RESULTS / "skill/attempt-1.md").read_text()
    citations = sorted(
        set(re.findall(r"system\.yaml:\d+(?:-\d+)?", skill_text)),
        key=lambda value: int(value.split(":", 1)[1].split("-", 1)[0]),
    )

    heading("1. Synthetic fixture")
    print(FIXTURE.read_text().rstrip())
    heading("2. Baseline evidence")
    print(f"Attempt scores: {baseline}; valid literal citations in attempt 1: 0")
    print("The raw response is stored at benchmarks/results/evidence-traced-threat-model/2026-12-29/baseline/attempt-1.md")
    heading("3. Skill-assisted evidence")
    print(f"Attempt scores: {skill}")
    print("Resolvable citations in attempt 1:")
    for citation in citations:
        print(f"- {citation}")
    heading("4. Measured result")
    print(f"Baseline mean: {sum(baseline) / len(baseline):.1f}/5")
    print(f"Skill-assisted mean: {sum(skill) / len(skill):.1f}/5")
    print("Scope: one model, one synthetic fixture, three attempts per condition.")


if __name__ == "__main__":
    main()
