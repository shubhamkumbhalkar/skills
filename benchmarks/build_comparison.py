#!/usr/bin/env python3
"""Build one comparison table from the three flagship benchmark score files."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BENCHMARKS = [
    ("Evidence-Traced Threat Model", "evidence-traced-threat-model"),
    ("Spec to Verified Code", "spec-to-verified-code"),
    ("Senior Mode", "senior-mode"),
]


def mean(values: list[int]) -> float:
    return round(sum(values) / len(values), 2)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    rows = []
    detail = {}
    for label, slug in BENCHMARKS:
        result_dir = ROOT / "benchmarks" / "results" / slug / args.date
        scores_path = result_dir / "scores.json"
        summary_path = result_dir / "summary.md"
        if not scores_path.exists() or not summary_path.exists():
            raise SystemExit(f"missing benchmark result: {scores_path}")
        payload = json.loads(scores_path.read_text())
        baseline = [row["score"]["total"] for row in payload["runs"] if row["condition"] == "baseline"]
        skill = [row["score"]["total"] for row in payload["runs"] if row["condition"] == "skill"]
        if len(baseline) != 3 or len(skill) != 3:
            raise SystemExit(f"{slug}: expected three attempts per condition")
        base_mean, skill_mean = mean(baseline), mean(skill)
        delta = round(skill_mean - base_mean, 2)
        summary_link = summary_path.relative_to((ROOT / args.output).parent).as_posix()
        rows.append(f"| [{label}]({summary_link}) | {base_mean}/5 | {skill_mean}/5 | {delta:+.2f} | 3 + 3 |")
        detail[slug] = {"baseline_attempts": baseline, "skill_attempts": skill, "baseline_mean": base_mean, "skill_mean": skill_mean, "delta": delta}
    output = ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(f"""# Flagship Skill Benchmark Comparison

Date: {args.date}
Model: `claude-sonnet-5.5`
Attempts: three baseline and three skill-assisted per benchmark

| Skill | Baseline mean | Skill mean | Difference | Attempts |
|---|---:|---:|---:|---:|
{chr(10).join(rows)}

## Attempt-level scores

```json
{json.dumps(detail, indent=2)}
```

## Reading the comparison

Each benchmark uses its own five-point rubric. Compare baseline and skill conditions within one row. Do not compare absolute scores between different rows as if the tasks share one difficulty scale.

Every linked summary includes prompts, scoring rules, raw model responses, and benchmark-specific caveats. Machine-local paths are redacted. Execution stderr remains local.
""")
    print(output)


if __name__ == "__main__":
    main()
