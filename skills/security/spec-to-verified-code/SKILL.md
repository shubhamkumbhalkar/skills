---
name: spec-to-verified-code
description: Turn a short feature prompt into production-ready code backed by a written contract, property tests, invariant checks, and a verification depth matched to the risk of the change. Built for AI coding agents working on auth, money, concurrency, and distributed state, where one green unit test proves almost nothing.
tags: [ai-coding-agents, agentic-workflows, verification, property-testing, code-review, production-readiness, security]
---

## Overview

Most agent-written code fails in the same way. The agent reads a vague prompt, writes plausible code, writes a test that mirrors the code it just wrote, sees green, and declares victory. The test and the code share the same wrong assumption, so the test cannot catch it.

This skill fixes the order of work. The agent writes the contract first, then the list of properties and failure modes, then the test harness, and only then the implementation. Verification depth is chosen up front from the risk of the change, so a log-line tweak stays a two-minute job and a token-refresh path gets property tests, concurrency checks, and an adversarial review.

What "verified" means here, in plain terms:

- Types and the compiler reject the illegal states you listed.
- Properties hold across thousands of generated inputs, not three hand-picked ones.
- Invariants are asserted at runtime on every call that crosses a trust or process boundary.
- Concurrency and distributed behavior are checked by a model or a deterministic simulation, not by hope.
- Every claim the agent makes is backed by a command you can rerun.

Machine proofs show up only where they are cheap and the blast radius is large. Kani for a Rust parser, Dafny for a small allocator, CBMC for a C ring buffer. The rest of the time, executable specs and generated inputs catch far more bugs per hour spent.

## Usage

### When to use

- The change touches authentication, authorization, signing, crypto, token or session handling.
- The change touches money, billing, quotas, or anything a customer can audit.
- The change touches concurrency, retries, idempotency, leases, or distributed state.
- The change touches parsing or deserializing input from outside your trust boundary.
- You are migrating data, rewriting a hot path, or changing a public API contract.
- You are reviewing agent-written code in any of the above and you want receipts, not vibes.
- You want a handoff artifact a reviewer can check in ten minutes.

### When not to use

- Prototypes, spikes, and throwaway scripts you will delete this week.
- Pure formatting, renames, comment and doc edits, dependency version bumps with no behavior change.
- Exploratory work where you do not yet know what correct means. Explore first, then run this skill on the part you decided to keep.
- Tiny changes to code that already has strong property tests covering the same properties. Extend the existing suite instead.
- Anything where the honest risk tier is R0 and you would be writing a TLA+ spec for a feature flag. Over-verification burns trust and review time.

### Risk tiers

Pick the tier in the first minute and say it out loud. The tier sets the floor, and you may go higher but not lower.

| Tier | Example | Required verification |
|---|---|---|
| R0 | Internal script, log change, local tool | Types compile, one happy-path test |
| R1 | Internal service feature, no customer data | Contract, unit tests on each failure mode, lint and build clean |
| R2 | Customer-facing behavior, reads customer data | R1 plus property tests on every stated property, boundary assertions, error-path tests |
| R3 | Auth, money, data loss, concurrency, external input parsing | R2 plus concurrency or distributed check, adversarial review pass, rollback plan, and a machine proof if the core is small enough |

Default to R3 when you cannot tell. Writing a proof for a feature flag is waste. Shipping an unchecked token refresh is worse.

## Process

**Phase 0, contract.** Restate the task as inputs, outputs, preconditions, postconditions, and the exact set of errors callers can see. Write down what the code must never do. List every assumption you are making about the system around you, and mark each one checked or unchecked. Stop and ask if two readings of the prompt would produce different code. In a non-interactive run, pick the narrower reading and record it in the contract.

**Phase 1, properties and failure modes.** Write five to twelve properties in the form "for all valid inputs, X holds." Good ones are round-trip (parse then serialize gives the input back), idempotency (applying twice equals applying once), invariance (total balance never changes), monotonicity, and bounds. Then list failure modes: empty input, maximum size, duplicate request IDs, clock skew, partial write, downstream timeout, concurrent callers on the same key. Each property and each failure mode gets an ID like P3 or F7.

**Phase 2, harness before code.** Write the tests now, against the contract, with the implementation still a stub that raises. Every test names the property or failure ID it covers. Run the suite and watch it fail for the right reason. A test that passes against a stub is a broken test, so delete it and write a real one.

**Phase 3, implementation.** Make illegal states unrepresentable first. Newtypes over bare strings, sum types over boolean pairs, non-empty collections, parsed values over raw ones. Then write the smallest code that turns the suite green. No speculative options, no unused config knobs, no abstractions with one caller.

**Phase 4, escalation.** Add property-based tests with a real generator library: Hypothesis for Python, jqwik for Java, fast-check for TypeScript, proptest for Rust, gopter for Go. Run at least 1000 cases and pin any shrunk counterexample as a regression test. Add assertions at process and trust boundaries for the invariants from Phase 1. For R3 concurrency work, write a deterministic simulation test with a controlled clock and injected faults, or model the protocol in TLA+ or P and check the safety and liveness properties you named. For a small self-contained core, run a bounded model checker or a proof tool and record the bound.

**Phase 5, adversarial pass.** Switch roles and attack your own diff. Try to break each property on purpose. Name the input, the interleaving, or the partial failure that would do it, then prove it cannot happen or fix the code. Walk the security checklist for the change: input validation at the boundary, authorization on every path and not just the happy one, no secrets in code or logs or error messages, no new listening socket or widened network reach or loosened storage permission without an explicit decision, parameterized queries, and output encoding. If the change does open network reach or weakens an existing auth check, stop and get a human decision before going further.

**Phase 6, production readiness.** Check the behavior under failure, not just success. Timeouts and retry budgets set, retries safe to repeat, backoff with jitter, bounded queues and bounded memory, no unbounded fan-out. One log line per decision with a correlation ID and no sensitive fields. Metrics for rate, errors, and latency. A rollback that does not need a code change, usually a flag defaulting to the old path. Backward compatibility across the deploy window, since old and new code will run at the same time.

**Phase 7, handoff.** Write a short VERIFICATION.md next to the change, or paste the same content into the code review description. Reviewers read this before the diff.


# Verification: <change name>

Risk tier: R2
Contract: <3 to 6 lines, inputs, outputs, errors, must-nevers>

## Properties
P1 round-trip encode/decode  -> tests/test_codec.py::test_roundtrip (1000 cases)
P2 idempotent on retry        -> tests/test_apply.py::test_idempotent (1000 cases)
...

## Failure modes
F1 duplicate request ID       -> covered, tests/test_apply.py::test_duplicate
F2 downstream timeout          -> covered, tests/test_client.py::test_timeout_budget
F3 clock skew > 5m             -> NOT covered, accepted, see note below

## Commands run
$ <build command>            PASS
$ <test command>             PASS, 42 tests, 1000 property cases each
$ <lint / type check>        PASS

## Known gaps
- F3: skew beyond 5m falls back to a hard reject. Chosen over silent accept.

## Rollback
Flag `feature.x.enabled=false` restores the previous path. No data migration.


### Rules the agent follows

- Never claim a test passed without showing the command and its result.
- Never write the implementation before the harness in R2 or R3.
- Never weaken a test to make it pass. Fix the code or change the contract in writing.
- Never leave a property unlinked to a test, and never leave a failure mode unmarked. Covered or accepted, both are fine, silent is not.
- Report uncovered gaps in the summary. A listed gap is a decision, a hidden gap is a defect.

## Prompt

Paste this into your coding agent, with the task on the first line.

text
TASK: <describe the change in one or two sentences>
REPO CONTEXT: <language, framework, test command, build command, lint command>

Work in phases. Finish each phase and show me the output before moving on. Do not
write implementation code before Phase 3.

PHASE 0, CONTRACT
Restate the task as: inputs with types and ranges, outputs, preconditions,
postconditions, the exact error set callers can observe, and a "must never" list.
List every assumption about surrounding systems and mark each CHECKED or UNCHECKED.
Assign a risk tier: R0 internal/throwaway, R1 internal feature, R2 customer-facing or
customer data, R3 auth, money, data loss, concurrency, or parsing untrusted input.
If the task reads two ways, pick the narrower reading and say which one you picked.

PHASE 1, PROPERTIES AND FAILURE MODES
Write 5 to 12 properties as "for all valid inputs, X holds", each with an ID P1, P2...
Prefer round-trip, idempotency, invariance, bounds, and monotonicity properties.
Then list failure modes with IDs F1, F2...: empty input, maximum size, duplicate
request IDs, clock skew, partial write, downstream timeout or error, concurrent
callers on the same key, and anything else specific to this change.

PHASE 2, HARNESS BEFORE CODE
Write the tests now against a stub that raises NotImplemented. Each test names the
P or F ID it covers in its name or a comment. Run the suite. Show me the failures.
If any test passes against the stub, it is testing nothing. Delete and rewrite it.

PHASE 3, IMPLEMENTATION
First make illegal states unrepresentable with types: newtypes instead of bare
strings, sum types instead of boolean pairs, parsed values instead of raw input.
Then write the smallest code that turns the suite green. No unused options, no
abstraction with a single caller, no speculative config.

PHASE 4, VERIFICATION ESCALATION (R2 and R3)
Add property-based tests with the generator library for this language. Run at least
1000 cases per property. Pin every shrunk counterexample as a named regression test.
Add runtime assertions for the Phase 1 invariants at process and trust boundaries.
For R3 with concurrency or distributed state: write a deterministic simulation test
with a controlled clock and injected faults, or write a TLA+ / P model and check the
safety and liveness properties you named. Say which you chose and why.
For R3 with a small self-contained core: run a bounded model checker or proof tool
and state the bound you proved it to.

PHASE 5, ADVERSARIAL PASS
Attack your own diff. For each property, describe the input, interleaving, or partial
failure that would break it, then either prove it cannot happen or fix the code.
Security check on the diff: input validation at the boundary, authorization on every
path including error paths, no secrets in code, logs, or error messages, parameterized
queries, output encoding, and no new listening socket, widened network reach, or
loosened storage permission. If the change does open network reach or weaken an
existing auth check, STOP and tell me before continuing.

PHASE 6, PRODUCTION READINESS
Check and report on: timeouts and retry budget, retry safety, backoff with jitter,
bounded memory and queues, one structured log line per decision with a correlation ID
and no sensitive fields, metrics for rate and errors and latency, a rollback that
needs no code change, and compatibility between old and new code during the deploy.

PHASE 7, HANDOFF
Write VERIFICATION.md with the contract, every P and F ID mapped to a test or marked
accepted with a reason, the exact commands you ran with their results, known gaps,
and the rollback plan.

HARD RULES
- Show the command and its real output for every claim that something passes.
- Never weaken a test to make it green. Fix the code, or change the contract in writing.
- Every property maps to a test. Every failure mode is covered or explicitly accepted.
- Report gaps in your final summary. A stated gap is fine. A hidden one is a defect.


### Shorter version for small changes

text
TASK: <one line>
Risk tier: R1

1. Contract: inputs, outputs, error set, must-nevers. 5 lines max.
2. Three to five properties and the failure modes that matter here.
3. Tests first, against a stub. Show them failing.
4. Implementation, smallest thing that passes.
5. Run build, tests, lint. Paste the output.
6. Summary: what is covered, what is not, how to roll back.


### Adapting it

Swap in your own commands and the verification tools your stack already has. Inside Amazon that usually means `brazil-build release` as the build and test step, the package's existing test framework, and the VERIFICATION.md content pasted into the code review description so reviewers see the property-to-test mapping before they read the diff. Keep the phase order and the hard rules. Those are the parts doing the work.
