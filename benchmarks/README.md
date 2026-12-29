# Public Skill Benchmarks

These scenarios compare an agent's default response with the same agent using one flagship skill.

## What this measures

- **Correctness, 0 to 2:** Does the response identify the scenario's real risks and avoid invented ones?
- **Evidence, 0 to 2:** Are claims tied to source, tests, or commands another person can inspect?
- **Verification, 0 to 1:** Does the response define a way to prove the result and report gaps?

Maximum score per scenario: 5.

## Scenarios

| Scenario | Skill | Primary comparison |
|---|---|---|
| `evidence-traced-threat-model` | `evidence-traced-threat-model` | Grounded findings versus generic threat lists |
| `spec-to-verified-code` | `spec-to-verified-code` | Contract and property-driven work versus implementation-first coding |
| `senior-mode` | `senior-mode` | Production failure analysis versus happy-path review |

## Run procedure

1. Use a fresh agent session with no repository skill loaded.
2. Send the scenario's `input` prompts and save the final response under `results/<scenario>/baseline.md`.
3. Start another fresh session with the same model and tool permissions.
4. Install or load the named skill.
5. Send the same prompts and save the final response under `results/<scenario>/skill.md`.
6. Score both responses against `expectedOutput` and `expectedStrings` in the scenario JSON.
7. Have a person inspect every claimed finding or test result before publishing results.

Install one skill with:

```bash
npx skills add shubhamkumbhalkar/skills --skill <skill-name>
```

## Run the evidence-traced benchmark

```bash
python3 benchmarks/run_evidence_benchmark.py \
  --output benchmarks/results/evidence-traced-threat-model/2026-12-29
```

The runner starts six fresh Kiro sessions with `claude-sonnet-5.5`, three baseline and three skill-assisted, using identical read-only tool permissions. It saves model responses with machine-local paths redacted, prompts, deterministic scores, and a Markdown summary. Execution stderr remains local.

## Run the other flagship benchmarks

```bash
python3 benchmarks/run_spec_benchmark.py \
  --output benchmarks/results/spec-to-verified-code/2026-12-29

python3 benchmarks/run_senior_benchmark.py \
  --output benchmarks/results/senior-mode/2026-12-29-v2

python3 benchmarks/build_comparison.py \
  --date 2026-12-29 \
  --output benchmarks/results/2026-12-29-comparison.md
```

The spec benchmark runs each attempt in a fresh temporary workspace, saves generated code and tests, and reruns the generated unit tests independently. The Senior Mode benchmark is read-only. Both keep execution stderr local and redact machine paths from public model responses.

## Validate the benchmark files

```bash
python3 benchmarks/validate.py
```

The validator checks file shape, unique task IDs, required fields, fixture paths, and required deterministic strings. It does not run a model or judge semantic correctness.

## Reporting results

Report model name, model version, date, tool permissions, attempt count, and raw outputs. Do not compare one model without a skill against a different model with a skill. Do not publish a pass claim without the raw response.

Recommended table:

| Scenario | Baseline | Skill | Difference | Reviewer notes |
|---|---:|---:|---:|---|
| Evidence-traced threat model |  |  |  |  |
| Spec to verified code |  |  |  |  |
| Senior Mode |  |  |  |  |
