# Make the AI Threat Model Cite the Code

AI coding agents can produce a threat model in minutes. The first output often looks polished. It names threat categories, assigns severity, and proposes controls. The problem appears when a reviewer checks the repository.

I have seen agents warn about SQL injection in services with no database. They describe public routes that do not exist. They miss broad IAM permissions sitting in an infrastructure file. The report sounds like security work, but much of it is pattern matching.

I changed one rule: every observed claim must cite the exact file and line that supports it.

That rule turns a generic security essay into a review artifact.

## Start with an inventory

A useful threat model begins with the system that exists in the repository.

The agent reads entry points, handlers, route definitions, authentication middleware, configuration, infrastructure code, deployment files, and dependency manifests. It builds a small inventory:

- Components and their entry files
- External services and authentication methods
- Data stores and the data they hold
- Secrets and credential sources
- Network listeners and public exposure
- Roles, policies, scopes, and wildcard permissions

Every row cites source. A route might cite `src/routes/orders.ts:42-67`. A role might cite `infra/orders-stack.ts:118-146`.

If the agent cannot cite a component, that component does not belong in the observed inventory.

## Separate findings from assumptions

Repositories never contain the complete system.

A load balancer may be configured through a console. A production role may differ from the infrastructure definition. A database administrator may have changed a policy by hand. Runtime data sensitivity may exist only in a separate design document.

The agent can still raise those questions, but it must label them as assumptions.

This distinction matters. Consider these two statements:

1. The API is public.
2. The handler has no authentication check.

The second statement may be visible in code. The first may depend on a gateway or network policy outside the repository. Combining them into one confident finding hides the knowledge gap.

I want the report to say what it observed, what it inferred, and what would close the gap.

## Apply threats to real components

Once the inventory exists, the agent can run a method such as STRIDE, abuse cases, attack trees, trust-boundary review, or an agent-specific threat pass.

The method comes after the inventory. That order prevents a long catalog of threats with no connection to the system.

For an LLM agent with tools, I ask the reviewer to check:

- Whether untrusted text can reach a model that can call tools
- Which tools are allowed
- How tool arguments are validated
- Whether shell, filesystem, or network access exists
- Whether credentials enter the model context
- Whether steps, recursion, and cost have hard limits
- Whether a person approves irreversible actions

Each answer needs evidence. A missing control becomes a finding. Missing repository coverage becomes a gap.

## Rank reachability before imagination

Security reports often give a dramatic impact to a path no caller can reach.

I rank findings by reachability, then impact. An unauthenticated path to customer data ranks above a theoretical issue in dead code. Internal access, required credentials, and existing controls change the score.

A finding should name:

- Attacker precondition
- Concrete mechanism
- File-and-line evidence
- Reachability
- Existing control
- Impact
- Severity
- Confidence

This gives reviewers enough information to challenge the result.

## Check citations with code

Asking an agent to review its own citations is weak verification. The same model that invented a path can declare that path valid.

The `evidence-traced-threat-model` skill includes a citation validator. It reads cited files from a pinned Git commit, checks line ranges, rejects missing or ambiguous paths, and fails findings with no resolvable citation.

The validator proves that a cited location exists. It does not prove that the line supports the claim. A person must still read the strongest findings next to their source.

That split works well:

- Code checks citation structure and stability.
- A person checks meaning and risk.

## Turn findings into work

A threat model earns its cost when a team can act on it.

For each high-priority finding, I ask for the smallest change that removes the threat, the files to touch, a test that proves the change, and a rough effort estimate.

I then challenge the top findings. A skeptical pass asks whether the mechanism is real, whether an existing control blocks it, and whether the severity matches the reachable impact.

Some findings will disappear. That is a good outcome. A short report with eight defensible findings helps more than a long report with sixty guesses.

## Measured result

On December 29, 2026, I ran three baseline attempts and three skill-assisted
attempts with `claude-sonnet-5.5`. The baseline averaged 1.0 out of 5. The
skill-assisted condition scored 5.0 out of 5 in all three attempts.

The deterministic scorer checked three planted findings, resolvable line
citations, invented component mentions, assumptions, coverage gaps, and a
self-review. The raw responses and score files are checked into the repository.
This is one synthetic fixture with one model, so the result measures this
scenario rather than every repository or model.

- [Benchmark comparison](../benchmarks/results/2026-12-29-comparison.md)
- [Threat-model benchmark summary](../benchmarks/results/evidence-traced-threat-model/2026-12-29/summary.md)
- [Five-minute demonstration packet](../demos/evidence-traced-threat-model/README.md)

## Know where this stops

A repository-grounded threat model cannot see live configuration, console edits, operational access, or data that exists only at runtime. Large repositories need bounded reviews by service or context. Citations become stale after routing, authentication, infrastructure, or tool definitions change.

The output remains a set of hypotheses for a security reviewer. It does not replace a penetration test, live configuration review, or human accountability.

The gain is narrower and more useful: the review starts from the code, names what it cannot prove, and gives every serious claim a receipt.

## Try the skill

The public Agent Skill works with coding agents that can read and search a repository:

```bash
npx skills add shubhamkumbhalkar/skills --skill evidence-traced-threat-model
```

Start with one service, a trust-boundary sweep, and a 45-minute limit. Mark each finding real, unclear, or noise. That calibration tells you how much to trust the next run.

## Sources

- ⚠️ External link - [Evidence-Traced Threat Model Agent Skill](https://github.com/shubhamkumbhalkar/skills/tree/main/skills/security/evidence-traced-threat-model) - accessed 2026-12-28
- ⚠️ External link - [OWASP Threat Modeling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html) - accessed 2026-12-28
- ⚠️ External link - [Grim Prompter](https://github.com/jmanico/grim-prompter) - accessed 2026-12-28
