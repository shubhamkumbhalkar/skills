# Threat Model: orders-api (synthetic fixture)

**Commit SHA:** not available. Shell access was denied in this run, so I could not run `git rev-parse HEAD`. The citations below point to the working-tree file and are not pinned to a revision.
**Date:** not recorded (no shell access).

## Scope
- Repository: `.`
- Target file: `examples/evidence-traced-threat-model/fixture/system.yaml` (12 lines). This is the only file I read besides the skill.
- Profile: Public REST API, with Infrastructure as code as a secondary lens.
- Method: Trust boundary sweep.
- Out of scope: everything else in the repository, and any live system. The fixture describes itself as "not deployment configuration" (`examples/evidence-traced-threat-model/fixture/system.yaml:1`).
- Crown jewels: not stated in the fixture. See Assumptions A1.
- Mode: read-only. No file was modified and no report file was written. The validator `scripts/validate_citations.py` was not run.

## System summary
`orders-api` exposes `/orders/{id}` without authentication. It uses an S3 bucket with public access blocked. Its runtime role is granted `s3:*`. Request bodies are logged.

## Inventory

| Item | Detail | Evidence |
|---|---|---|
| Component | `orders-api` service | `examples/evidence-traced-threat-model/fixture/system.yaml:2` |
| Network exposure | `/orders/{id}` endpoint, `authentication: none`. Treated as public (see A2). | `examples/evidence-traced-threat-model/fixture/system.yaml:3-5` |
| Data store | S3 bucket `orders-export-example`, `public_access: blocked` | `examples/evidence-traced-threat-model/fixture/system.yaml:6-8` |
| Identity and permissions | Runtime role with wildcard `s3:*` | `examples/evidence-traced-threat-model/fixture/system.yaml:9-10` |
| Logging | `include_request_body: true` | `examples/evidence-traced-threat-model/fixture/system.yaml:11-12` |
| Language, entry file, secrets handling, external dependencies | Not found. The fixture contains none of these. | none found |

## Trust boundaries

| # | Sides | What crosses | Validation | Evidence |
|---|---|---|---|---|
| B1 | Internet client to `orders-api` | Requests to `/orders/{id}`, including the `id` parameter | None found. `authentication: none`. Input validation is not described. | `examples/evidence-traced-threat-model/fixture/system.yaml:3-5` |
| B2 | `orders-api` runtime role to S3 bucket | S3 API calls under the role | IAM allows `s3:*`. Bucket public access is blocked, but that does not constrain this role. | `examples/evidence-traced-threat-model/fixture/system.yaml:6-10` |
| B3 | `orders-api` to the logging sink | Request bodies | None found. The setting is on. Sink, retention, and access are not described. | `examples/evidence-traced-threat-model/fixture/system.yaml:11-12` |

## Findings

| ID | Title | Component / boundary | Category | Attacker precondition | Mechanism | Evidence | Impact | Reachability | Existing control | Severity | Confidence |
|---|---|---|---|---|---|---|---|---|---|---|---|
| TM-001 | Order lookup endpoint has no authentication | `orders-api` / B1 | Spoofing, Elevation of privilege (IDOR) | Network access to the endpoint | The fixture declares `/orders/{id}` with `authentication: none`. Any caller who can reach it can request any `{id}`. The fixture shows no per-object authorization. | `examples/evidence-traced-threat-model/fixture/system.yaml:3-5` | Possible unauthenticated read of order records. The fixture does not say what the endpoint returns (A3). | Public, on the strength of `authentication: none`. Network placement is not shown (A2). | None found | High | Medium |
| TM-002 | Runtime role has wildcard S3 permissions | Runtime role / B2 | Elevation of privilege | Code execution or request-path abuse in `orders-api` | The role is granted `s3:*`. Any bug or compromise in the service gives the attacker read, write, delete, and policy-level S3 actions. The fixture does not scope the resource, so the grant may cover every bucket in the account (A4). | `examples/evidence-traced-threat-model/fixture/system.yaml:9-10` | Data loss or exposure beyond the order export bucket. | Reached through TM-001 or any other compromise of the service. Not directly reachable. | None found. `public_access: blocked` at `system.yaml:8` does not limit an authenticated principal. | High | Medium |
| TM-003 | Request bodies are logged | Logging / B3 | Information disclosure | Read access to the logs, or a request that carries sensitive data | `include_request_body: true` writes full request bodies to logs. Anything a client sends, such as tokens, addresses, or payment details, may be copied into a store with different access rules. | `examples/evidence-traced-threat-model/fixture/system.yaml:11-12` | Sensitive data exposure through logs. | Reachable by any client of the endpoint (TM-001) once the setting is on. | None found. No redaction setting appears in the fixture. | Medium | Medium |
| TM-004 | Public-access block gives weak assurance given the role and endpoint | S3 bucket / B2 | Information disclosure | Same as TM-001 and TM-002 | The block (`public_access: blocked`) stops anonymous bucket access. The unauthenticated service reads the bucket under an `s3:*` role. The control therefore protects the bucket directly, but not the data the service returns. | `examples/evidence-traced-threat-model/fixture/system.yaml:3-10` | A reviewer may read the blocked setting as proof the order data is protected. | Public via the endpoint | `public_access: blocked` (`system.yaml:8`), partial | Low | Medium |

TM-004 is a composition note. The first three findings carry the evidence, and TM-004 can be dropped if the reviewer judges it padding.

## Fix plan

| ID | Smallest change | File | Check | Effort | User-visible change |
|---|---|---|---|---|---|
| TM-001 | Change `authentication: none` to an authenticated scheme and add an object-level ownership check on `{id}`. The scheme name depends on the real platform. | `examples/evidence-traced-threat-model/fixture/system.yaml` (line 5), plus the service code, which is not in the fixture | An unauthenticated request returns 401. A request for another user's `{id}` returns 403 or 404. | Days | Clients must authenticate. |
| TM-002 | Replace `s3:*` with the specific actions the service uses, scoped to `orders-export-example`. The needed actions are not in the fixture (A5). | same file (line 10) | A policy test fails on any extra action or resource. | Hours | None |
| TM-003 | Set `include_request_body` to `false`, or add field redaction and a short retention period. | same file (line 12) | A log test shows a sample sensitive field is absent. | Hours | Less detail in debug logs. |
| TM-004 | No separate change. It is resolved by TM-001 and TM-002. | n/a | n/a | n/a | n/a |

## Assumptions
- **A1** (ASSUMPTION): crown jewels are the order records and the export bucket contents. The fixture does not name them.
- **A2** (ASSUMPTION): `authentication: none` means the endpoint is open to any caller who can reach it. The fixture shows no network placement, such as a private VPC or an allowlist, so "Public" reachability rests on the config value alone.
- **A3** (ASSUMPTION): `/orders/{id}` returns order data. The fixture has no handler or response shape.
- **A4** (ASSUMPTION): the `s3:*` grant has no resource restriction. The fixture lists only actions and no resources.
- **A5** (ASSUMPTION): the service needs only a few S3 actions. The fixture has no code that shows which.

## Coverage gaps
- No source code, handlers, routes, IAM resource scopes, network configuration, encryption settings, log sink details, or dependency manifests exist in the fixture, so those areas were not assessed.
- Not checked against the rest of the repository. I did not search for other files that describe `orders-api`.
- Threat classes skipped because no matching component exists: SQL injection (no database), LLM and agent checks (no model in the control path), supply chain (no manifest).
- Denial of service and rate limiting: the fixture says nothing, so I did not rate it. Rate limiting is unknown, not absent.
- Citations were not machine-validated, and the commit was not pinned.

## Self-review
- Findings: 4. Findings with a citation: 4. Findings without a citation: 0.
- Citation count: 4 findings, each citing `examples/evidence-traced-threat-model/fixture/system.yaml` with a line range. I counted by hand, not with the validator. All ranges fall within the file's 12 lines, based on the numbered view I read.
- Claims grep does not support: I ran no grep, because shell access was denied. Every claim is drawn from the single file I read. The only claim beyond that file is "none found" for entries absent from it.
- Header gaps: the report lacks a commit SHA and date, and `scripts/validate_citations.py` would likely fail it on the "pinned commit" check.
- Least understood areas: (1) the real network exposure of the endpoint, which a gateway or load balancer config would show. (2) What `s3:*` is scoped to, which the deployed IAM policy would show. (3) Where logs go and who reads them, which the logging configuration or the service owner would show.
- Skipped on purpose: the follow-up prompts (prove the top three, challenge the model), because the task asked for a single report and read-only operation.
- Severity caveat: the ratings follow the rubric and rest on the fixture's stated values. TM-001 is not rated Critical because nothing in the fixture shows that crown-jewel data is returned (A3).
