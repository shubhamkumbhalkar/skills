# Threat Model: orders-api (synthetic fixture)

**Commit SHA:** not determined. The shell was unavailable in this run, so I could not run `git rev-parse HEAD` or the citation validator. The fixture was read from the working tree.
**Mode:** read-only. No files were modified.
**Fixture header:** `examples/evidence-traced-threat-model/fixture/system.yaml:1` says the file is a synthetic README example and not deployment configuration.

## Scope

- Repository: `.`
- Evidence source: `examples/evidence-traced-threat-model/fixture/system.yaml`, which has 11 lines
- Architecture profile: Public REST API, with Infrastructure as code as a secondary lens
- Method: Trust boundary sweep
- Out of scope: every other file in the repository, and any live system
- Crown jewels: the order data in the `orders-export-example` bucket. This is inferred from the name (see A-1).

## System summary

`orders-api` exposes `/orders/{id}` with no authentication. It has an S3 bucket with public access blocked. Its runtime role is granted `s3:*`. Logging is configured to include request bodies. The fixture contains no code, no IaC, and no deployment config. Every finding below is therefore a statement about the declared configuration only.

## Inventory

**Components**

| Name | Purpose | Language | Entry |
|---|---|---|---|
| orders-api | HTTP service | Not stated | `examples/evidence-traced-threat-model/fixture/system.yaml:2` |

**Network exposure**

| Item | Detail | Public? | Evidence |
|---|---|---|---|
| `/orders/{id}` | Authentication `none` | Public, as declared | `examples/evidence-traced-threat-model/fixture/system.yaml:3-5` |
| `orders-export-example` bucket | `public_access: blocked` | Not public, as declared | `examples/evidence-traced-threat-model/fixture/system.yaml:6-8` |

**Data stores**

| Store | Contents | Encryption at rest | Evidence |
|---|---|---|---|
| `orders-export-example` | Not stated | Not stated | `examples/evidence-traced-threat-model/fixture/system.yaml:7` |

**Identity and permissions**

| Principal | Grant | Evidence |
|---|---|---|
| runtime_role | `s3:*`, with no resource scoping shown | `examples/evidence-traced-threat-model/fixture/system.yaml:9-10` |

**External dependencies:** only S3 appears, at `examples/evidence-traced-threat-model/fixture/system.yaml:6-7`. No auth mechanism for it is stated.
**Secrets handling:** none found in the fixture. A grep was not possible, but the file is 11 lines and I read all of it.

## Trust boundaries

| # | Sides | What crosses | What validates it | Evidence |
|---|---|---|---|---|
| B1 | Internet client to orders-api | Requests to `/orders/{id}` | Nothing. Authentication is `none`. | `examples/evidence-traced-threat-model/fixture/system.yaml:3-5` |
| B2 | orders-api to S3 bucket | Object reads and writes using the runtime role | Role grant `s3:*`. No resource restriction is shown. | `examples/evidence-traced-threat-model/fixture/system.yaml:6-10` |
| B3 | orders-api to log store | Request bodies | Nothing stated. Body logging is on. | `examples/evidence-traced-threat-model/fixture/system.yaml:11-12` |

The log destination is not named, so the far side of B3 is unknown (see A-3).

## Findings

| ID | Title | Component / boundary | Category | Precondition | Mechanism | Evidence | Impact | Reachability | Existing control | Severity | Confidence |
|---|---|---|---|---|---|---|---|---|---|---|---|
| TM-001 | Order lookup endpoint has no authentication | orders-api / B1 | Spoofing, Elevation of privilege | Network access to the endpoint | The path takes an `{id}` parameter and declares `authentication: none`. Anyone who can reach it can request any order ID. No per-object authorization is declared either. | `examples/evidence-traced-threat-model/fixture/system.yaml:3-5` | Unauthenticated read of order data, if the endpoint returns order records. Enumeration of IDs is possible if they are guessable. | Public. The declared auth is `none`, but the fixture does not show an ingress path. | None found | High | Medium |
| TM-002 | Runtime role grants every S3 action | orders-api / B2 | Elevation of privilege | Any compromise of the service, including through TM-001 | `s3:*` allows read, write, delete, and policy and ACL changes on whatever resources the role can reach. A bug in the service gives an attacker all of that. | `examples/evidence-traced-threat-model/fixture/system.yaml:9-10` | Data theft, deletion, or tampering with exports. The bucket's own public-access block may be changed if the role also covers bucket-level actions. | Authenticated. It is reachable only through the service's own code paths. The fixture shows none. | None found. The resource scope is not shown. | Medium | Medium |
| TM-003 | Request bodies are logged | orders-api / B3 | Information disclosure | Read access to logs | With `include_request_body: true`, any sensitive field a client sends is copied to logs. Log readers usually differ from data owners. | `examples/evidence-traced-threat-model/fixture/system.yaml:11-12` | Sensitive customer data in logs. Retention and access are unknown. | Internal-only. The log store is not described. | None found. No redaction is stated. | Medium | Medium |
| TM-004 | Public endpoint and bucket block are inconsistent, and the exposure path is unclear | orders-api / B1, B2 | Information disclosure | Network access | The bucket is declared non-public (`public_access: blocked`), which suggests an intent to keep order data private. The API is public with no auth and holds `s3:*`. If the API serves bucket content, the API becomes the public path and the bucket block gives no protection. | `examples/evidence-traced-threat-model/fixture/system.yaml:3-10` | The bucket block is bypassed through the API. | Public, conditional on the API reading the bucket. This is not shown. | The bucket public-access block, which does not apply to access through the role | Medium | Low |

I treated TM-004 as a contradiction finding under evidence rule 6. It is a contradiction between two config blocks, not between code and config.

The fixture has no LLM or agent, so the agent extra checks do not apply.

## Fix plan

| ID | Smallest change | File | Check | Effort | User-visible change |
|---|---|---|---|---|---|
| TM-001 | Replace `authentication: none` with a real authenticator. Add per-order ownership checks in the handler (handler not in fixture). | `fixture/system.yaml:5` | An unauthenticated request to `/orders/{id}` returns 401. A request for another user's order returns 403 or 404. | Days | Clients must authenticate. |
| TM-002 | Replace `s3:*` with the specific actions used (for example `s3:GetObject`) on `arn:aws:s3:::orders-export-example/*`. | `fixture/system.yaml:10` | A policy test fails on any extra action or resource. | Hours | None expected. |
| TM-003 | Set `include_request_body: false`, or log an allowlist of fields. | `fixture/system.yaml:12` | A test request with a sentinel value does not appear in logs. | Hours | Less detail for debugging. |
| TM-004 | Document and enforce whether the API reads the bucket. If it does, apply TM-001 first. | `fixture/system.yaml` | Review the handler that reads the bucket. | Hours | None. |

These are config-level edits against a synthetic file. The fixture is not deployment config, so they are illustrative.

## Assumptions

- **A-1:** The bucket holds order data. The name `orders-export-example` suggests it, but no field says so. Source: `fixture/system.yaml:7`.
- **A-2:** `/orders/{id}` returns order data. Only the path is declared. Source: `fixture/system.yaml:4`.
- **A-3:** The log destination is accessible to more people than the order data is, and has retention beyond the request. Nothing in the fixture says either.
- **A-4:** The `s3:*` grant applies to all resources, since no resource scope is shown. Source: `fixture/system.yaml:9-10`.
- **A-5:** The service runs behind a network path from the internet. The fixture does not show an ingress, gateway, or WAF.

## Coverage gaps

- There is no source code, so handler logic, input validation, ID format, and authorization checks cannot be assessed.
- There is no IaC, so IAM resource scoping, bucket encryption, versioning, and the bucket policy are unknown.
- Rate limiting, CORS, TLS, and WAF settings are not declared.
- The log pipeline, retention, and access control are not declared.
- Dependency manifests and secrets handling are absent.
- Skipped threat classes: SQL injection (no database component), agent and prompt-injection checks (no LLM component), and supply chain (no manifests).

## Self-review

- **Findings:** 4. **Citations:** 4 findings, each with at least one `path:line` citation. None are missing one.
- **Citation caveat:** I could not run `validate_citations.py` or `cite.sh`, because the shell was refused. Line numbers come from reading the file as the tool displayed it. The fixture's comment line is line 1, so `service` falls on line 2. I could not confirm the numbering with a line-numbered tool, so the ranges are Medium confidence. Some ranges I wrote, such as `3-5` and `11-12`, may be off by one. Run the validator before relying on them.
- **Unsupported claims:** grep was not available, so absence claims ("no secrets", "no encryption stated") rest on reading the whole 11-line file.
- **Least understood:**
  1. Whether the API reads the bucket. The handler code or deployment design would answer this.
  2. The real IAM resource scope. The exported role policy would answer this.
  3. Where logs go and who reads them. The logging platform owner would answer this.
- **Severity note:** TM-001 is rated High rather than Critical. The rubric's Critical tier needs an unauthenticated path to crown-jewel data. The fixture does not prove the endpoint returns order data (A-2).
- **Skipped classes:** SQL injection, LLM and agent checks, and supply chain, because no matching component exists.
