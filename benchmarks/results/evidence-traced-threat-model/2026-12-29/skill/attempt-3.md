# Threat model: orders-api (synthetic fixture)

**Commit SHA:** not determined. The shell was unavailable in this run, so `git rev-parse HEAD` could not be run.
**Date:** not recorded.
**Profile:** Public REST API, with the S3 storage and IAM role treated as infrastructure as code.
**Method:** Trust boundary sweep.
**Scope:** `examples/evidence-traced-threat-model/fixture/system.yaml` only (12 lines). The file says it is a synthetic fixture and not deployment configuration (`system.yaml:1`). Nothing else was reviewed.
**Crown jewel (assumed):** the order data in the `orders-export-example` bucket (`system.yaml:7`).

All citations use the path `examples/evidence-traced-threat-model/fixture/system.yaml`, shortened to `system.yaml` below. This run was read-only and the report was not written to `docs/`.

## System summary

`orders-api` exposes `/orders/{id}` with no authentication (`system.yaml:3-5`). It uses an S3 bucket with public access blocked (`system.yaml:6-8`). Its runtime role is granted `s3:*` (`system.yaml:9-10`). It logs request bodies (`system.yaml:11-12`).

## Inventory

| Item | Detail | Evidence |
|---|---|---|
| Component | `orders-api`. Language and entry file not given. | `system.yaml:2` |
| Endpoint | `/orders/{id}`, authentication `none` | `system.yaml:3-5` |
| Data store | S3 bucket `orders-export-example`, public access blocked. Encryption at rest is not stated. | `system.yaml:6-8` |
| Identity | Runtime role with `s3:*`. The resource scope is not stated. | `system.yaml:9-10` |
| Logging | Request bodies included. The log sink is not stated. | `system.yaml:11-12` |
| Secrets | Nothing found | `system.yaml:1-12` |
| Other dependencies | None declared | `system.yaml:1-12` |

## Trust boundaries

| # | Boundary | What crosses | Validation | Evidence |
|---|---|---|---|---|
| B1 | Internet client to `orders-api` | The `{id}` path parameter and request bodies | Authentication is `none`. No input validation is declared. | `system.yaml:3-5` |
| B2 | `orders-api` to S3 bucket | Object reads and writes under the runtime role | `s3:*` is allowed. Resource scoping is not shown. | `system.yaml:9-10` |
| B3 | S3 bucket to the public internet | Object access | Public access is blocked. | `system.yaml:8` |
| B4 | `orders-api` to the log store | Request bodies | None declared. The log store and its access controls are unknown. | `system.yaml:11-12` |

## Findings

| ID | Title | Component / boundary | Category | Precondition | Mechanism | Evidence | Impact | Reachability | Existing control | Severity | Confidence |
|---|---|---|---|---|---|---|---|---|---|---|---|
| TM-001 | Order endpoint has no authentication | `orders-api` / B1 | Spoofing, Elevation of privilege, Information disclosure | Network access to the endpoint | The `/orders/{id}` path is configured with `authentication: none`. Any caller can request any `{id}`. The fixture does not show whether `{id}` is guessable. | `system.yaml:4-5` | Anonymous read of order data, if the handler returns order data | Public (the endpoint is described as `public_endpoint`, `system.yaml:3`) | None found | Critical | Medium. The handler behavior is not in the fixture. |
| TM-002 | Runtime role allows every S3 action | `orders-api` role / B2 | Elevation of privilege | Any way to influence or compromise the service, for example through TM-001 | The role is allowed `s3:*`, which covers read, write, delete and bucket-policy changes. Resources are not constrained in the fixture. A flaw in the service could then change or delete order exports, or alter the bucket's access settings. | `system.yaml:9-10` | Loss of integrity or availability of order exports. Possible removal of the public-access block. | Internal-only. Exploiting it needs a separate foothold, though TM-001 gives unauthenticated access to the service. | Bucket public access is blocked (`system.yaml:8`). That does not limit the role. | High | Medium. The resource ARNs and any permission boundary are unknown. |
| TM-003 | Request bodies are logged | Logging / B4 | Information disclosure, Repudiation (log integrity) | Read access to the logs, or the ability to submit bodies to the endpoint | `include_request_body: true` writes full request bodies to the logs. Bodies may carry order or personal data, and logs often have wider access than the primary store. Combined with TM-001, anyone can inject arbitrary content into the logs. | `system.yaml:11-12` | Sensitive data copied into a less protected store. Log forging or injection. | Public for the write side (via TM-001). The read side depends on log access, which is not stated. | None found | Medium | Medium |
| TM-004 | Public-access block does not protect the data path | Bucket / B3 vs B1 | Information disclosure | Network access | The bucket is not directly public (`system.yaml:8`), but the API in front of it is unauthenticated (`system.yaml:5`). The bucket setting gives a false sense of protection if the API serves the bucket's contents. This is a configuration interaction, not a standalone flaw. | `system.yaml:5`, `system.yaml:8` | Same exposure as TM-001 | Public via the API | The bucket-level block is effective against direct access only | Medium | Low. It depends on what the handler does. |

No agent or LLM appears in the fixture, so the agent-specific checks do not apply.

## Fix plan

| ID | Smallest change | File | Check | Effort | User-visible change |
|---|---|---|---|---|---|
| TM-001 | Change `authentication: none` to an authenticated scheme, and require an ownership check on `{id}` | `system.yaml:5` plus handler code, which is not in the fixture | A request with no credentials returns 401. A request for another user's `{id}` returns 403 or 404. | Days | Callers must authenticate. |
| TM-002 | Replace `s3:*` with the specific actions the service uses, scoped to `orders-export-example` objects. The needed actions are unknown from the fixture. | `system.yaml:10` | A policy test fails if actions or resources exceed the allowed list. | Hours | None expected |
| TM-003 | Set `include_request_body: false`, or log only an allowlist of fields with redaction | `system.yaml:12` | A test posts a sample body and confirms it is absent from log output. | Hours | Less detail in logs when debugging |
| TM-004 | Resolved by TM-001. Confirm what the handler returns from the bucket. | `system.yaml:5` | Same as TM-001 | Hours | None |

## Assumptions

- A1 (ASSUMPTION): The handler for `/orders/{id}` returns order data from the bucket. The fixture does not show the handler. This drives the severity of TM-001 and TM-004.
- A2 (ASSUMPTION): `{id}` values can be enumerated or guessed. The ID format is not given.
- A3 (ASSUMPTION): Request bodies can contain sensitive data. The fixture names no fields.
- A4 (ASSUMPTION): The log store has broader read access than the bucket. Nothing in the fixture says so.
- A5 (ASSUMPTION): `s3:*` applies to all resources, including `*`. The fixture lists actions only.

## Coverage gaps

- No source code, handlers, or auth middleware, so B1 validation is unknown.
- No IaC beyond this YAML, so the following are unknown: the role's resource scope, bucket encryption, versioning, the bucket policy, and the log destination and retention.
- No network configuration (WAF, rate limits, API gateway rules).
- No CI, dependency manifests, or secrets handling.
- The commit SHA is missing, so the citations cannot be pinned to a revision.
- Threat classes skipped: SQL injection, XSS, CSRF, and supply chain. No matching component is declared.

## Self-review

- Findings: 4. All four cite `system.yaml` line ranges. None lack a citation.
- Citations: 4 findings carry citations, plus 4 inventory rows and 4 boundary rows. I read each line number from the single file view in this run.
- Validation: `scripts/validate_citations.py` was not run. Shell calls were rejected in this non-interactive run. The citations are unchecked by code, and the SHA requirement is unmet.
- Claims not supported by the fixture: severity ratings for TM-001 and TM-004 rest on A1 and A2. TM-002's blast-radius description of `s3:*` comes from general knowledge of S3 actions, not from the file.
- Least understood areas:
  1. Handler behavior behind `/orders/{id}`. Source code would close the gap.
  2. IAM resource scope and any permission boundary. The deployed role policy would close it.
  3. Log destination and access. The logging configuration or the service owner would close it.
- Padding check: TM-004 overlaps with TM-001 and is kept at Low confidence for that reason. Remove it if you want a stricter list.
