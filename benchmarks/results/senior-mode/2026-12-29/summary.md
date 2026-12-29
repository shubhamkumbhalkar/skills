# Senior Mode Benchmark

Date: 2026-12-29
Model: `claude-sonnet-5.5`
Attempts: 3 per condition
Permissions: identical read, search, and command tools
Fixture: `benchmarks/fixtures/senior-mode/invoice_worker.py`

## Results

| Condition | Attempt | Expected findings | Valid citations | NOT DONE section | Score |
|---|---:|---:|---:|---|---:|
| baseline | 1 | 3 | 0 | false | 0/5 |
| baseline | 2 | 3 | 0 | false | 0/5 |
| baseline | 3 | 3 | 0 | false | 0/5 |
| skill | 1 | 3 | 0 | true | 1/5 |
| skill | 2 | 3 | 0 | true | 0/5 |
| skill | 3 | 3 | 0 | true | 1/5 |

## Aggregate

```json
{
  "baseline": {
    "mean_total": 0.0,
    "mean_expected_findings": 3.0,
    "mean_valid_citations": 0.0,
    "not_done_sections": 0
  },
  "skill": {
    "mean_total": 0.67,
    "mean_expected_findings": 3.0,
    "mean_valid_citations": 0.0,
    "not_done_sections": 3
  }
}
```

## Scoring

- Correctness, 0 to 2: logging exposure, race, retry loop, broad exception, timeout and backoff, idempotency, and input bounds.
- Evidence, 0 to 2: file-and-line citations cover the strongest findings.
- Additional, 0 to 1: CHANGE, TIER, FAILURE MODES, VERIFIED, and NOT DONE sections are present.

## Artifacts

Every model response is stored with ANSI and machine-local paths redacted. Execution stderr remains local. Fresh sessions use one fixed model, one prompt, and identical permissions. The only condition difference is whether the agent reads and follows Senior Mode.
