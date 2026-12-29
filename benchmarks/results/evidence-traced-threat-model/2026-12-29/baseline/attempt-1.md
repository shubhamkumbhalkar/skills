# Threat model: orders-api (synthetic fixture)

**Scope:** `examples/evidence-traced-threat-model/fixture/system.yaml` only. I read this one file and changed nothing. The file says it is not deployment configuration, so every finding describes the fixture as written, not a live service.

## System as described (evidence)

| Element | Fixture value |
|---|---|
| Public endpoint | `/orders/{id}`, `authentication: none` |
| Storage | bucket `orders-export-example`, `public_access: blocked` |
| Runtime role | `actions: ["s3:*"]` |
| Logging | `include_request_body: true` |

## Trust boundaries swept

1. Internet to the API (the public endpoint).
2. API runtime to the object store (the runtime role and the bucket).
3. API to the log sink (logging).

## Findings

**F1. Unauthenticated access to order records. High.**
- Evidence: `public_endpoint.authentication: none` on `/orders/{id}`.
- Boundary: Internet to API.
- Threat: Any caller can request an order by ID. If IDs are guessable or sequential, an attacker can enumerate them and read other customers' orders (information disclosure, broken object-level authorization). With no identity there is also no per-caller rate limit or accountability.
- Mitigation: Require authentication, check that the caller owns the order, use non-sequential IDs, and apply throttling.
- Assumption: The endpoint returns order data. The fixture does not show the response.

**F2. Runtime role is over-privileged. High.**
- Evidence: `runtime_role.actions: ["s3:*"]`. No resource scoping is shown.
- Boundary: API runtime to object store.
- Threat: A flaw in the API, such as SSRF or injection, gives the attacker every S3 action. That includes deleting or overwriting objects and changing bucket policy or public access settings. The bucket's `public_access: blocked` setting could be undone with `s3:PutBucketPolicy` or `s3:PutBucketPublicAccessBlock`. Depending on the resource scope, the role may also reach other buckets.
- Mitigation: Grant only the needed actions, for example `s3:GetObject` and `s3:PutObject`. Scope them to the bucket ARN and a prefix. Add a permissions boundary.
- Assumption: The role's resource scope is unknown, so the worst case is account-wide S3 access.

**F3. Request bodies are logged. Medium.**
- Evidence: `logging.include_request_body: true`.
- Boundary: API to log sink.
- Threat: Request bodies can hold personal data, payment details, or tokens. The logs then store that data. It reaches whoever can read the logs and persists for the log retention period.
- Mitigation: Turn off body logging by default, or redact and allowlist fields. Restrict log access and set a retention limit.
- Assumption: Orders carry sensitive fields. A GET on `/orders/{id}` may have no body, so the exposure depends on which methods the service accepts.

**F4. The F1 and F2 combination multiplies impact. Medium to High.**
- Evidence: F1 and F2 together.
- Threat: An unauthenticated entry point sits on a role with broad S3 rights. Any exploitable bug is reachable by anyone and is worth more.
- Mitigation: Fix F1 and F2. Fixing either one alone reduces the impact.

## Controls that hold up (as stated)

- `public_access: blocked` on the bucket reduces direct exposure of exports. F2 shows that the runtime role could weaken it.

## Assumptions

- The fixture accurately represents the intended design.
- `/orders/{id}` returns order data and may accept more than GET.
- The bucket holds order exports, judging by its name.
- "Blocked" means S3 Block Public Access is enabled at the bucket level.

## Coverage gaps

The fixture does not describe the following, so I could not assess them:
- TLS, network exposure, WAF, and any API gateway in front of the service.
- HTTP methods, input validation, and the response schema.
- Bucket encryption (KMS), versioning, access logging, and the bucket policy.
- Log sink location, access controls, and retention.
- Secrets handling, dependencies, deployment pipeline, and other callers or internal services.
- Availability and abuse concerns such as rate limiting and denial of service.
- Repudiation: there are no audit logging details beyond request-body logging.

## Self-review

- Every finding traces to a specific field in the file. Impact statements go beyond the literal text, and I marked those as assumptions.
- I did not read other files in the example directory, because a listing command was declined. Context there could change severities.
- Severities are judgment calls based on the fixture alone. They assume the data is sensitive and the service is internet-reachable.
- I used a trust-boundary sweep, so threats inside a single component, such as business logic flaws, are out of scope.
