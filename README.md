# Shubham Kumbhalkar: Agent Skills

Agent Skills for making AI-generated engineering work safer, verifiable, and accountable under production conditions.

The collection comes from more than ten years of building and running distributed systems. It works with Claude Code, Codex, Cursor, Kiro, and tools that support the open [Agent Skills standard](https://agentskills.io).

## Install

```bash
npx skills add shubhamkumbhalkar/skills
```

Pick the skills you want and the agent(s) to install them on. To grab a single skill:

```bash
npx skills add shubhamkumbhalkar/skills --skill distributed-systems-design-review
```

## Start with these five

These flagship skills cover security evidence, code verification, production engineering, change risk, and live-system migration.

| Skill | Use it for | What you get | Sample |
|---|---|---|---|
| [**evidence-traced-threat-model**](skills/security/evidence-traced-threat-model/) | Threat-modeling a repository, service, agent, RAG application, MCP server, or infrastructure package | A threat model where every observed claim cites a file and line, plus a validator that checks citations against a pinned commit | [Threat model](examples/evidence-traced-threat-model/sample-report.md) |
| [**spec-to-verified-code**](skills/security/spec-to-verified-code/) | Auth, money, concurrency, parsing, retries, migrations, and other high-risk changes | A written contract, properties, failure modes, tests before implementation, risk-matched verification, and a reviewer-ready handoff | [Verification handoff](examples/spec-to-verified-code/VERIFICATION.md) |
| [**senior-mode**](skills/security/senior-mode/) | Steering a coding agent that writes or reviews production code | A fixed check for blast radius, failure modes, retries, concurrency, data safety, authorization, operations, and rollback | [Senior review](examples/senior-mode/sample-review.md) |
| [**change-safety**](skills/architecture/change-safety/) | Deployments, infrastructure changes, pipeline edits, destructive commands, and difficult-to-reverse actions | Research of the apply mechanism, a pre-mortem, recovery steps, a safer-alternative check, and a confirmation gate | [Change preflight](examples/change-safety/preflight.md) |
| [**zero-downtime-migration**](skills/architecture/zero-downtime-migration/) | Service, datastore, region, and platform migrations | A phased plan using dual writes, backfill, shadow verification, incremental cutover, and rollback at every stage | [Migration plan](examples/zero-downtime-migration/plan.md) |

Quick install:

```bash
npx skills add shubhamkumbhalkar/skills --skill evidence-traced-threat-model
npx skills add shubhamkumbhalkar/skills --skill spec-to-verified-code
npx skills add shubhamkumbhalkar/skills --skill senior-mode
npx skills add shubhamkumbhalkar/skills --skill change-safety
npx skills add shubhamkumbhalkar/skills --skill zero-downtime-migration
```

## Full catalog

Organized by category under `skills/<category>/<name>/`. Install any one by name (the
`--skill` flag matches the skill's name, wherever it lives in the tree):

```bash
npx skills add shubhamkumbhalkar/skills --skill distributed-systems-design-review
```

### Architecture

| Skill | Use it when |
|---|---|
| [**change-safety**](skills/architecture/change-safety/) | A change touches shared or production state and you need to understand apply order, failure modes, recovery, and safer alternatives before acting. |
| [**distributed-systems-design-review**](skills/architecture/distributed-systems-design-review/) | Reviewing a design, RFC, architecture, or pull request for idempotency, retry, backpressure, consistency, failure handling, and observability. |
| [**zero-downtime-migration**](skills/architecture/zero-downtime-migration/) | Planning or reviewing a live service, datastore, or region migration with staged cutover and rollback. |

### AI engineering

| Skill | Use it when |
|---|---|
| [**anti-algorithm**](skills/ai/anti-algorithm/) | Creative output feels generic and you need several deliberately different directions before choosing one. |
| [**anti-slop-humanizer**](skills/ai/anti-slop-humanizer/) | Removing machine-made writing habits while preserving facts and voice, including English, Indonesian, and beta Mandarin. |
| [**genai-production-readiness**](skills/ai/genai-production-readiness/) | Reviewing an LLM feature for evals, prompt injection, guardrails, human review, privacy, latency, cost, and observability. |
| [**html-deck-with-speaker-notes**](skills/ai/html-deck-with-speaker-notes/) | Turning rough material into a self-contained HTML slide deck with a timed speaker track. |
| [**persona-loop**](skills/ai/persona-loop/) | Testing and refining an assistant persona through blind comparison against real human writing. |
| [**prompt-armor**](skills/ai/prompt-armor/) | Hardening prompts, recovering from false refusals, and running best-of-N generation with a judge. |
| [**time-series-forecasting-review**](skills/ai/time-series-forecasting-review/) | Reviewing forecasting data, backtests, baselines, seasonality, metrics, drift, and retraining choices. |

### Security and verification

| Skill | Use it when |
|---|---|
| [**evidence-traced-threat-model**](skills/security/evidence-traced-threat-model/) | Producing a repository-grounded threat model with file-and-line evidence and citation validation. |
| [**senior-mode**](skills/security/senior-mode/) | Applying a production-engineering checklist before an agent writes or reviews code. |
| [**spec-to-verified-code**](skills/security/spec-to-verified-code/) | Turning a feature request into a contract, property tests, failure checks, implementation, and verification evidence. |

### Technical writing and explanation

| Skill | Use it when |
|---|---|
| [**amazon-design-doc-writer**](skills/writing/amazon-design-doc-writer/) | Drafting a design document, one-pager, or proposal through structured questions and review. |
| [**design-doc-review-autopilot**](skills/writing/design-doc-review-autopilot/) | Drafting, checking evidence, running critic panels, revising, and preparing a design for a decision meeting. |
| [**inkworks-3d-explainer**](skills/writing/inkworks-3d-explainer/) | Building a self-contained interactive 3D explanation of a system, protocol, request path, or agent workflow. |
| [**stack-diagram**](skills/writing/stack-diagram/) | Turning a short stack description into a Mermaid or SVG architecture diagram with official service logos. |
| [**humanizer**](writing/humanizer/) | Preserving an author's voice while removing filler, buzzwords, repetitive structure, and common AI writing tells. |

### Productivity

| Skill | Use it when |
|---|---|
| [**portable-agent-skills-library**](skills/productivity/portable-agent-skills-library/) | Turning repeated agent instructions into one reusable skill library shared by Claude Code, Codex, and Kiro. |
| [**svg-diagram-from-json**](skills/productivity/svg-diagram-from-json/) | Rendering publication-quality SVG diagrams from a repeatable JSON specification. |

### Developer tools

| Skill | Use it when |
|---|---|
| [**engineer-skill-pack**](skills/devtools/engineer-skill-pack/) | Adding a portable `.agents` skill library to a repository for coding, review, debugging, and release workflows. |
| [**paywall-decision-review**](skills/devtools/paywall-decision-review/) | Reviewing a paywall or pricing experiment using net revenue, mature cohorts, and guardrail metrics. |
| [**phonebox-ai-desk-panel**](skills/devtools/phonebox-ai-desk-panel/) | Reusing an Android phone as a local coding dashboard and permission-control panel. |
| [**quantum-safe-migration**](skills/devtools/quantum-safe-migration/) | Inventorying cryptography and planning a tested hybrid post-quantum migration using standard implementations. |
| [**visual-style-prompt-builder**](skills/devtools/visual-style-prompt-builder/) | Creating a reusable visual style card with positive, negative, model-specific, and shot-level prompts. |

### Design

| Skill | Use it when |
|---|---|
| [**editorial-image-prompt**](design/editorial-image-prompt/) | Generating an article-specific featured-image metaphor with a rotating handmade editorial style. |

## How to choose

- Need a security artifact grounded in code: start with `evidence-traced-threat-model`.
- Need safer agent-written code: start with `spec-to-verified-code`.
- Want one rule file across a production repository: start with `senior-mode`.
- About to deploy, migrate, delete, or promote: run `change-safety` first.
- Planning a live migration: use `zero-downtime-migration`.
- Reviewing an architecture: use `distributed-systems-design-review`.
- Shipping an LLM feature: use `genai-production-readiness`.

## Article drafts

These drafts explain the ideas behind the two leading skills. They are stored here for review and have not been published externally.

- [Make the AI Threat Model Cite the Code](articles/make-ai-threat-models-cite-code.md)
- [Stop Letting the Coding Agent Grade Its Own Work](articles/stop-agent-grading-own-work.md)

## Benchmarks

The [`benchmarks/`](benchmarks/) folder contains paired baseline-versus-skill scenarios for the three highest-ranked skills. The scenarios follow the AIM benchmark JSON shape and include deterministic expectations, synthetic fixtures, and a local validator.

```bash
python3 benchmarks/validate.py
```

## Why these exist

A coding agent can produce a plausible answer quickly. The difficult part is proving that the answer matches the repository, survives failure, and can be reversed safely.

These skills turn that discipline into repeatable workflows. They ask for evidence, expose assumptions, match verification depth to risk, and leave a short artifact another engineer can review.

## Contributing

Issues and pull requests are welcome. The most useful contributions are:

- A public repository where a skill was used
- A finding the skill caught or missed
- A false positive with enough context to reproduce it
- A before-and-after example
- A compatibility fix for another coding agent

## Adoption evidence

The repository tracks public usage without treating self-authored examples as external impact. See [ADOPTION.md](ADOPTION.md) for the current baseline, evidence rules, and event ledger.

```bash
python3 scripts/adoption_snapshot.py
```

## About

Built by **Shubham Kumbhalkar**, a software engineer focused on distributed systems, cloud platforms, security, and applied Generative AI.

- Portfolio: https://shubhamkumbhalkar.github.io
- LinkedIn: https://www.linkedin.com/in/shubham-kumbhalkar/
- BLOG@CACM: https://cacm.acm.org/blogcacm/the-real-cost-of-ai-code-shows-up-30-days-later/

## License

MIT
