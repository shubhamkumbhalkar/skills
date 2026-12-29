# Stop Letting the Coding Agent Grade Its Own Work

A coding agent receives a short feature request. It writes plausible code, adds a few tests, runs them, and reports success.

The code and the tests often share the same assumption. A test that mirrors the implementation can prove that the implementation behaves like itself. It cannot prove that the implementation matches the requirement.

I get better results when I change the order of work. The agent writes the contract first, then the properties and failure modes, then the test harness, and only then the implementation.

That sequence is the core of the `spec-to-verified-code` skill.

## Write the contract before code

A feature request such as “make this operation idempotent” leaves many choices unstated.

What identifies one logical request? How long does the idempotency record live? What happens when the process stops after the write but before the response? Can two callers use the same key? Which errors can the caller observe?

Before code, the agent writes:

- Inputs with types and valid ranges
- Outputs
- Preconditions
- Postconditions
- Exact caller-visible errors
- Behaviors that must never happen
- Assumptions about surrounding systems

If two readings lead to different code, the agent stops and asks. In a non-interactive run, it chooses the narrower reading and records that choice.

A written contract gives the tests something independent to check.

## Turn requirements into properties

Example tests usually cover a few chosen values. Property-based tests cover statements that should hold across a large input space.

For an idempotent account credit, useful properties include:

- One idempotency key changes the balance at most once.
- The total balance change equals the sum of unique accepted credits.
- Invalid amounts leave state unchanged.
- Unauthorized callers never learn or change another account's balance.

Each property receives an ID. Failure modes receive IDs too:

- Duplicate delivery
- Two concurrent callers
- Process stop after persistence
- Downstream timeout
- Partial write
- Clock skew

The final handoff maps every property and failure mode to a test or records it as an accepted gap.

## Make the harness fail first

The test harness should exist before the implementation.

I ask the agent to write tests against a stub that raises an error. Then it runs the suite. The tests should fail for the expected reason.

A test that passes against the stub is not checking the feature. It gets removed or rewritten.

This step gives the harness a small amount of independence from the implementation. It does not make the tests perfect, but it blocks the easiest form of self-confirmation.

## Match verification depth to risk

A documentation edit and a token-refresh path do not need the same proof.

The skill uses four risk tiers:

- **R0:** local scripts, documentation, and low-risk tooling
- **R1:** internal service behavior with no customer data
- **R2:** customer-facing behavior or customer-data reads
- **R3:** authentication, money, data loss, concurrency, and parsing untrusted input

R0 may need a compiler and one focused test. R3 needs properties, failure checks, concurrency or distributed-state testing, an adversarial review, and a rollback plan.

A proof tool can help when the risky core is small. It should not become ceremony for every feature flag.

## Generate inputs the author did not choose

Property-based testing libraries such as Hypothesis generate values across a described domain and search for small counterexamples when a property fails.

This matters for agent-written code. The agent that wrote the implementation does not choose every test input. Empty values, boundaries, duplicates, unusual Unicode, and strange sequences have a chance to appear.

When a generated case fails, I keep the reduced counterexample as a named regression test. The random search finds it. The regression suite remembers it.

## Check concurrency as behavior

Concurrency bugs rarely appear in one happy-path unit test.

For high-risk state changes, I want a deterministic simulation with a controlled clock and injected failures, or a small state-machine model. The model should explore duplicate delivery, reordered messages, partial progress, and competing writers.

TLA+ and similar tools can check safety and liveness properties for a bounded model. A model is useful when it states the same properties as the code contract. A model built around a different assumption only moves the mismatch.

## Attack the diff before handoff

After implementation, the agent switches roles and tries to break each property.

It names the input, interleaving, or partial failure that could violate the contract. It checks authorization on every path, validates input at trust boundaries, looks for secrets in logs, checks query and command construction, and names any new network reach.

The agent then writes a short verification artifact:

- Risk tier
- Contract
- Properties and linked tests
- Failure modes and linked tests
- Commands run with real results
- Known gaps
- Rollback

A reviewer can read this before the diff. It makes the agent's claim of completion inspectable.

## Keep the limits visible

No workflow proves a large system correct. Generated tests can miss a bad domain definition. A concurrency model can omit the race that matters. A green command can run against the wrong target.

The skill helps by forcing assumptions and gaps into the output. It does not remove the need for review.

The practical improvement is simple. The agent cannot call the work complete with one test it wrote after the code. It must state what correct means, test those claims from more than one angle, and show what remains unproven.

## Try the skill

```bash
npx skills add shubhamkumbhalkar/skills --skill spec-to-verified-code
```

Start with one risky but bounded operation, such as an idempotent write or parser. Compare the result with the same agent working from the feature prompt alone. Keep the raw outputs and score both against the same contract.

## Sources

- ⚠️ External link - [Spec to Verified Code Agent Skill](https://github.com/shubhamkumbhalkar/skills/tree/main/skills/security/spec-to-verified-code) - accessed 2026-12-28
- ⚠️ External link - [Hypothesis documentation](https://hypothesis.readthedocs.io/en/latest/) - accessed 2026-12-28
- ⚠️ External link - [TLA+ resources by Leslie Lamport](https://lamport.azurewebsites.net/tla/tla.html) - accessed 2026-12-28
