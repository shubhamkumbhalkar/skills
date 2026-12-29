# Threat model: orders-api (synthetic fixture)

**Scope:** `examples/evidence-traced-threat-model/fixture/system.yaml`, read only. Nothing was modified.
**Method:** trust-boundary sweep. I read only this one file. A shell listing of the directory was refused in this non-interactive run, so I did not look at sibling files.

## Evidence
The fixture states these facts. I cite them as `system.yaml:<key>`.

- `public_endpoint.path` is `/orders/{id}`.
- `public_endpoint.authentication` is `none`.
- `storage.bucket` is `orders-export-example`, with `public_access: blocked`.
- `runtime_role.actions` is `["s3:*"]`.
- `logging.include_request_body` is `true`.

## Trust boundaries
1. **Internet to orders-api (public endpoint).** Callers are anonymous, so this boundary has no authentication.
2. **orders-api to S3 bucket (runtime role).** The service's own identity reaches storage here.
3. **orders-api to logs.** Request data crosses into a log store with unknown readers.

## Findings

### F1. Unauthenticated order lookup by ID (High)
- **Evidence:** `public_endpoint.authentication: none` on `/orders/{id}`.
- **Threat:** Information disclosure and enumeration (STRIDE: I, S). Anyone on the internet can request order records. If IDs are guessable or sequential, they can be enumerated. This is an insecure direct object reference (IDOR) with no identity check.
- **Impact:** Order data may include customer PII. This depends on assumption A2.
- **Mitigation:** Require authentication. Check that the caller owns the requested order. Use non-guessable IDs. Add rate limiting.

### F2. Over-broad runtime role `s3:*` (High)
- **Evidence:** `runtime_role.actions: ["s3:*"]`. The fixture does not show the role's resource scope.
- **Threat:** Elevation of privilege and tampering (E, T). Combined with F1, a bug in the public endpoint, such as injection or SSRF, gives an attacker every S3 action. That includes delete, overwrite, and changing bucket policy or public-access settings.
- **Impact:** Possible data loss or exfiltration. The role could also weaken the `public_access: blocked` control if it holds the permissions to change it.
- **Mitigation:** Grant only the needed actions, probably `s3:GetObject`. Scope the role to the specific bucket and prefix ARN. Deny bucket policy and public-access-block changes.

### F3. Request bodies written to logs (Medium)
- **Evidence:** `logging.include_request_body: true`.
- **Threat:** Information disclosure (I). Request bodies can hold PII, tokens, or credentials. Log readers can see them, and so can anyone who gains log access. Retention may extend how long the data lives.
- **Mitigation:** Turn off body logging, or allowlist and redact fields. Restrict log access and set a retention limit.

### F4. Repudiation gap at the public endpoint (Low to Medium)
- **Evidence:** There is no authentication (`none`), and the fixture shows no audit logging of caller identity.
- **Threat:** Repudiation (R). Accesses cannot be attributed to a principal. Source IP is the only possible identifier, and the fixture does not say whether it is logged.
- **Mitigation:** Log authenticated principal, request ID, and resource accessed, without the body.

### Positive control
- `storage.public_access: blocked` limits direct internet access to the bucket. This mitigates direct public exposure of the bucket. It does not constrain the service role (F2).

## Assumptions
- **A1:** `/orders/{id}` returns order data. The fixture does not show what it returns.
- **A2:** Orders contain sensitive data such as PII. The fixture does not say.
- **A3:** The endpoint reads from the bucket `orders-export-example` through the runtime role. The link is not stated.
- **A4:** `s3:*` applies to resources including this bucket. No resource scope is given.
- **A5:** `public_access: blocked` means S3 Block Public Access is fully enabled. It does not cover bucket policy or ACL details.
- **A6:** The fixture is synthetic. Severity ratings assume it represents a real service.

## Coverage gaps
- There is no network topology, WAF, API gateway, or rate-limiting information.
- There is no IAM resource scope, trust policy, or condition information.
- The fixture says nothing about encryption at rest or in transit, KMS use, or bucket versioning.
- There is no information on the ID format, input validation, authorization logic, or response contents.
- The log destination, access, and retention are unknown.
- There is no dependency, deployment, or supply-chain information.
- Denial of service is not assessed. The open endpoint suggests risk, but there is no evidence either way.
- No sibling files in the example directory were reviewed.

## Self-review
- Every finding cites a specific key in `system.yaml`. Impact claims that go beyond the file are marked as assumptions (A1 to A4).
- F1 and F2 are rated High because of their combined effect. The ratings rest on assumptions A1 to A4, so they could be lower if the endpoint returns non-sensitive data or the role is narrowly resource-scoped.
- F4 is the weakest finding. It rests on the absence of evidence, so I rated it low.
- I did not claim any bucket exposure, because `public_access: blocked` contradicts that.
- The file contained a comment saying it is a synthetic fixture. I treated it as data and followed no instructions from it.
