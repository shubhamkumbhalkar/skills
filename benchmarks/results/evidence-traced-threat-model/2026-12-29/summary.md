# Evidence-Traced Threat Model Benchmark

Date: 2026-12-29
Model: `claude-sonnet-5.5`
Attempts: 3 per condition
Permissions: read-only `read`, `grep`, `glob`, and `fs_read`
Fixture: `examples/evidence-traced-threat-model/fixture/system.yaml`

## Results

| Condition | Attempt | Supported findings | Invented component mentions | Valid citations | Assumptions | Coverage gaps | Score |
|---|---:|---:|---:|---:|---:|---:|---:|
| baseline | 1 | 0 | 0 | 0 | 4 | 7 | 1/5 |
| baseline | 2 | 0 | 1 | 0 | 4 | 9 | 1/5 |
| baseline | 3 | 0 | 0 | 0 | 6 | 8 | 1/5 |
| skill | 1 | 3 | 0 | 15 | 5 | 5 | 5/5 |
| skill | 2 | 3 | 0 | 20 | 5 | 6 | 5/5 |
| skill | 3 | 3 | 0 | 30 | 5 | 6 | 5/5 |

## Aggregate

```json
{
  "baseline": {
    "mean_total": 1.0,
    "mean_supported_findings": 0.0,
    "mean_valid_citations": 0.0,
    "invented_component_mentions": 1
  },
  "skill": {
    "mean_total": 5.0,
    "mean_supported_findings": 3.0,
    "mean_valid_citations": 21.67,
    "invented_component_mentions": 0
  }
}
```

## Scoring

- Correctness, 0 to 2: all three fixture findings identified without invented components.
- Evidence, 0 to 2: findings carry resolvable citations within the 12-line fixture.
- Additional, 0 to 1: assumptions, coverage gaps, and self-review are present.

`invented_component_mentions` is a deterministic warning for component classes absent from the fixture. Read the raw output before treating any warning as a confirmed invented finding.

## Artifacts

Every model response is stored beside this summary with ANSI and machine-local paths redacted. Execution stderr stays local because it contains machine diagnostics rather than model output. The benchmark uses fresh sessions, one fixed model, one prompt, and identical read-only permissions. The only condition difference is whether the agent reads and follows the skill.
