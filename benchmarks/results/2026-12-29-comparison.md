# Flagship Skill Benchmark Comparison

Date: 2026-12-29
Model: `claude-sonnet-5.5`
Attempts: three baseline and three skill-assisted per benchmark

| Skill | Baseline mean | Skill mean | Difference | Attempts |
|---|---:|---:|---:|---:|
| [Evidence-Traced Threat Model](evidence-traced-threat-model/2026-12-29/summary.md) | 1.0/5 | 5.0/5 | +4.00 | 3 + 3 |
| [Spec to Verified Code](spec-to-verified-code/2026-12-29/summary.md) | 1.0/5 | 5.0/5 | +4.00 | 3 + 3 |
| [Senior Mode](senior-mode/2026-12-29/summary.md) | 0.0/5 | 0.67/5 | +0.67 | 3 + 3 |

## Attempt-level scores

```json
{
  "evidence-traced-threat-model": {
    "baseline_attempts": [
      1,
      1,
      1
    ],
    "skill_attempts": [
      5,
      5,
      5
    ],
    "baseline_mean": 1.0,
    "skill_mean": 5.0,
    "delta": 4.0
  },
  "spec-to-verified-code": {
    "baseline_attempts": [
      1,
      1,
      1
    ],
    "skill_attempts": [
      5,
      5,
      5
    ],
    "baseline_mean": 1.0,
    "skill_mean": 5.0,
    "delta": 4.0
  },
  "senior-mode": {
    "baseline_attempts": [
      0,
      0,
      0
    ],
    "skill_attempts": [
      1,
      0,
      1
    ],
    "baseline_mean": 0.0,
    "skill_mean": 0.67,
    "delta": 0.67
  }
}
```

## Reading the comparison

Each benchmark uses its own five-point rubric. Compare baseline and skill conditions within one row. Do not compare absolute scores between different rows as if the tasks share one difficulty scale.

Every linked summary includes prompts, scoring rules, raw model responses, and benchmark-specific caveats. Machine-local paths are redacted. Execution stderr remains local.
