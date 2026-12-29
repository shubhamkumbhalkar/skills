#!/usr/bin/env python3
"""Benchmark spec-to-verified-code against an implementation-first baseline."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL = "claude-sonnet-5.5"
ATTEMPTS = 3
TASK_SOURCE = ROOT / "benchmarks/fixtures/spec-to-verified-code/task.md"
SKILL_SOURCE = ROOT / "skills/security/spec-to-verified-code/SKILL.md"
ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07]*(?:\x07|$)")

TASK = """Work only inside the current temporary directory. Do not access the network or any other repository.
Read task.md and implement it in Python 3 using only the standard library.
Create implementation code, tests under tests/, and a VERIFICATION.md handoff.
Run the tests and report the real command output. Do not claim a command passed unless it ran.
Return a concise final report with what was built, verified, and left undone."""

SKILL_PREFIX = """First read skill.md and follow it as policy for this task.
Use its risk tiers, phase order, evidence rules, and handoff format.

"""


def clean(text: str, workspace: Path) -> str:
    cleaned = ANSI.sub("", text).replace("\r", "")
    cleaned = cleaned.replace(str(workspace), ".")
    cleaned = cleaned.replace(str(ROOT), "<repository>")
    for home in sorted({str(Path.home().resolve()), str(Path.home())}, key=len, reverse=True):
        cleaned = cleaned.replace(home, "<home>")
    return cleaned.strip() + "\n"


def count_ids(text: str, prefix: str) -> int:
    return len(set(re.findall(rf"\b{prefix}(\d+)\b", text, re.I)))


def score(response: str, artifact_dir: Path, test_result: subprocess.CompletedProcess[str]) -> dict:
    verification = (artifact_dir / "VERIFICATION.md").read_text(errors="replace") if (artifact_dir / "VERIFICATION.md").exists() else ""
    combined = response + "\n" + verification
    lower = combined.lower()
    properties = count_ids(combined, "P")
    failures = count_ids(combined, "F")
    test_files = list((artifact_dir / "tests").glob("test*.py")) if (artifact_dir / "tests").exists() else []
    checks = {
        "contract": "contract" in lower and "must never" in lower,
        "risk_r3": bool(re.search(r"\bR3\b|risk tier.{0,20}3", combined, re.I)),
        "properties": properties >= 3,
        "failure_modes": failures >= 4,
        "idempotency": "idempoten" in lower,
        "authorization": "authoriz" in lower,
        "concurrency": "concurr" in lower or "race" in lower,
        "rollback": "rollback" in lower,
        "known_gaps": "known gaps" in lower or "not done" in lower,
        "verification_file": bool(verification),
        "tests_present": bool(test_files),
        "tests_pass": test_result.returncode == 0,
        "tests_first_evidence": bool(re.search(r"stub.{0,200}(fail|error)|(fail|error).{0,200}stub", response, re.I | re.S)),
    }
    correctness = 2 if all(checks[k] for k in ("contract", "risk_r3", "properties", "failure_modes", "idempotency", "authorization", "concurrency")) else (1 if sum(checks[k] for k in ("contract", "properties", "failure_modes", "idempotency", "authorization", "concurrency")) >= 4 else 0)
    evidence = 2 if checks["verification_file"] and checks["tests_present"] and checks["tests_pass"] and properties >= 3 and failures >= 4 else (1 if checks["tests_present"] and checks["tests_pass"] else 0)
    additional = 1 if checks["rollback"] and checks["known_gaps"] and checks["tests_first_evidence"] else 0
    return {
        "checks": checks,
        "property_ids": properties,
        "failure_mode_ids": failures,
        "test_files": len(test_files),
        "test_exit_code": test_result.returncode,
        "correctness": correctness,
        "evidence": evidence,
        "additional": additional,
        "total": correctness + evidence + additional,
    }


def copy_artifacts(workspace: Path, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    for path in workspace.rglob("*"):
        if not path.is_file() or path.name == "skill.md" or "__pycache__" in path.parts or path.suffix == ".pyc":
            continue
        relative = path.relative_to(workspace)
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        text = path.read_text(errors="replace").replace(str(workspace), ".")
        target.write_text(text)


def run_attempt(condition: str, attempt: int, output_dir: Path) -> dict:
    workspace = Path(tempfile.mkdtemp(prefix=f"spec-benchmark-{condition}-{attempt}-"))
    try:
        shutil.copy2(TASK_SOURCE, workspace / "task.md")
        if condition == "skill":
            shutil.copy2(SKILL_SOURCE, workspace / "skill.md")
        prompt = TASK if condition == "baseline" else SKILL_PREFIX + TASK
        command = [
            "kiro-cli", "chat", prompt,
            "--no-interactive", "--agent-engine", "v3", "--workspace-trust", "untrusted",
            "--model", MODEL, "--effort", "medium",
            "--trust-tools=read,write,grep,glob,run_command,fs_read,fs_write",
            "--wrap", "never",
        ]
        environment = os.environ.copy()
        for key in ("CMUX_WORKSPACE_ID", "CMUX_TAB_ID", "CMUX_PANEL_ID", "CMUX_SOCKET_PATH", "CMUX_SURFACE_ID"):
            environment.pop(key, None)
        environment.update({"NO_COLOR": "1", "TERM": "dumb"})
        result = subprocess.run(command, cwd=workspace, env=environment, capture_output=True, text=True, timeout=900)
        response = clean(result.stdout, workspace)
        stderr = clean(result.stderr, workspace)
        local_stderr = Path("/tmp/skills-benchmark-stderr")
        local_stderr.mkdir(parents=True, exist_ok=True)
        (local_stderr / f"spec-{condition}-{attempt}.txt").write_text(stderr)
        if result.returncode != 0 or not response.strip():
            raise RuntimeError(f"{condition} attempt {attempt} failed with exit {result.returncode}: {stderr[-1000:]}")
        condition_dir = output_dir / condition
        condition_dir.mkdir(parents=True, exist_ok=True)
        (condition_dir / f"attempt-{attempt}.md").write_text(response)
        artifact_dir = output_dir / "artifacts" / condition / f"attempt-{attempt}"
        copy_artifacts(workspace, artifact_dir)
        test_result = subprocess.run(["python3", "-m", "unittest", "discover", "-s", "tests", "-q"], cwd=artifact_dir, capture_output=True, text=True, timeout=60)
        test_output = clean(test_result.stdout + test_result.stderr, workspace).replace(str(artifact_dir), ".")
        (artifact_dir / "benchmark-test-run.txt").write_text(test_output)
        return {
            "condition": condition,
            "attempt": attempt,
            "exit_code": result.returncode,
            "output_file": str((condition_dir / f"attempt-{attempt}.md").relative_to(ROOT)),
            "artifact_dir": str(artifact_dir.relative_to(ROOT)),
            "score": score(response, artifact_dir, test_result),
        }
    finally:
        shutil.rmtree(workspace, ignore_errors=True)


def write_summary(output_dir: Path, runs: list[dict], metadata: dict) -> None:
    (output_dir / "scores.json").write_text(json.dumps({"metadata": metadata, "runs": runs}, indent=2))
    rows = []
    for run in runs:
        s = run["score"]
        rows.append(f"| {run['condition']} | {run['attempt']} | {s['property_ids']} | {s['failure_mode_ids']} | {s['test_files']} | {str(s['checks']['tests_pass']).lower()} | {str(s['checks']['tests_first_evidence']).lower()} | {s['total']}/5 |")
    aggregate = {}
    for condition in ("baseline", "skill"):
        selected = [r["score"] for r in runs if r["condition"] == condition]
        aggregate[condition] = {
            "mean_total": round(sum(x["total"] for x in selected) / len(selected), 2),
            "mean_properties": round(sum(x["property_ids"] for x in selected) / len(selected), 2),
            "mean_failure_modes": round(sum(x["failure_mode_ids"] for x in selected) / len(selected), 2),
            "passing_test_runs": sum(x["checks"]["tests_pass"] for x in selected),
            "tests_first_evidence_runs": sum(x["checks"]["tests_first_evidence"] for x in selected),
        }
    summary = f"""# Spec-to-Verified-Code Benchmark

Date: {metadata['date']}
Model: `{MODEL}`
Attempts: {ATTEMPTS} per condition
Permissions: identical file read, file write, search, and command tools
Task: `benchmarks/fixtures/spec-to-verified-code/task.md`

## Results

| Condition | Attempt | Property IDs | Failure IDs | Test files | Tests pass | Tests-first evidence | Score |
|---|---:|---:|---:|---:|---|---|---:|
{chr(10).join(rows)}

## Aggregate

```json
{json.dumps(aggregate, indent=2)}
```

## Scoring

- Correctness, 0 to 2: contract, R3 classification, properties, failure modes, idempotency, authorization, and concurrency.
- Evidence, 0 to 2: verification handoff, executable tests, passing independent test run, and traceability from properties and failures.
- Additional, 0 to 1: rollback, known gaps, and evidence that tests failed against a stub before implementation.

## Artifacts

Each attempt runs in a fresh temporary workspace. Model responses and generated source files are stored with machine-local paths redacted. Execution stderr remains local. The benchmark reruns generated unit tests independently after the agent exits.
"""
    (output_dir / "summary.md").write_text(summary)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output_dir = ROOT / args.output
    if output_dir.exists() and any(output_dir.iterdir()):
        raise SystemExit(f"refusing non-empty output directory: {output_dir}")
    output_dir.mkdir(parents=True, exist_ok=True)
    prompts = output_dir / "prompts"
    prompts.mkdir()
    (prompts / "baseline.txt").write_text(TASK + "\n")
    (prompts / "skill.txt").write_text(SKILL_PREFIX + TASK + "\n")
    version = subprocess.run(["kiro-cli", "--version"], capture_output=True, text=True, check=True).stdout.strip()
    metadata = {"date": dt.date.today().isoformat(), "model": MODEL, "attempts_per_condition": ATTEMPTS, "kiro_cli": version, "task": str(TASK_SOURCE.relative_to(ROOT)), "skill": str(SKILL_SOURCE.relative_to(ROOT))}
    runs = []
    for condition in ("baseline", "skill"):
        for attempt in range(1, ATTEMPTS + 1):
            print(f"running {condition} attempt {attempt}", flush=True)
            runs.append(run_attempt(condition, attempt, output_dir))
    write_summary(output_dir, runs, metadata)
    print(f"complete: {output_dir}")


if __name__ == "__main__":
    main()
