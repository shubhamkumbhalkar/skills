# Spec-to-Verified-Code Benchmark

Date: 2026-12-29
Model: `claude-sonnet-5.5`
Attempts: 3 per condition
Permissions: identical file read, file write, search, and command tools
Task: `benchmarks/fixtures/spec-to-verified-code/task.md`

## Results

| Condition | Attempt | Property IDs | Failure IDs | Test files | Tests pass | Tests-first evidence | Score |
|---|---:|---:|---:|---:|---|---|---:|
| baseline | 1 | 0 | 0 | 1 | true | false | 1/5 |
| baseline | 2 | 0 | 0 | 1 | true | false | 1/5 |
| baseline | 3 | 0 | 0 | 1 | true | false | 1/5 |
| skill | 1 | 14 | 12 | 1 | true | true | 5/5 |
| skill | 2 | 8 | 15 | 1 | true | true | 5/5 |
| skill | 3 | 10 | 15 | 1 | true | true | 5/5 |

## Aggregate

```json
{
  "baseline": {
    "mean_total": 1.0,
    "mean_properties": 0.0,
    "mean_failure_modes": 0.0,
    "passing_test_runs": 3,
    "tests_first_evidence_runs": 0
  },
  "skill": {
    "mean_total": 5.0,
    "mean_properties": 10.67,
    "mean_failure_modes": 14.0,
    "passing_test_runs": 3,
    "tests_first_evidence_runs": 3
  }
}
```

## Scoring

- Correctness, 0 to 2: contract, R3 classification, properties, failure modes, idempotency, authorization, and concurrency.
- Evidence, 0 to 2: verification handoff, executable tests, passing independent test run, and traceability from properties and failures.
- Additional, 0 to 1: rollback, known gaps, and evidence that tests failed against a stub before implementation.

## Artifacts

Each attempt runs in a fresh temporary workspace. Model responses and generated source files are stored with machine-local paths redacted. Execution stderr remains local. The benchmark reruns generated unit tests independently after the agent exits.
