# Threat Model: orders-api (synthetic fixture)

**Source:** `examples/evidence-traced-threat-model/fixture/system.yaml` (read-only). It is the only evidence available. Every finding cites a line or key from it.
**Method:** trust-boundary sweep. The file declares four boundaries: internet to API, API to storage, API to logs, and runtime identity.

## Findings

### F1. Unauthenticated public endpoint (High)
- **Evidence:** `public_endpoint.path: /orders/{id}`, `authentication: none`.
- **Boundary:** internet to API.
- **Threat:** Anyone can request any order by ID. Order data is disclosed (information disclosure). If IDs are sequential or guessable, the whole set can be enumerated (IDOR). An anonymous caller can also drive load against the service (denial of service) with no identity to rate limit or revoke.
- **Mitigation:** Require authentication (for example IAM/SigV4, OIDC, or Midway for internal callers). Check that the caller owns the order. Use non-guessable IDs and add throttling.
- **Caveat:** The method (GET or other) is not stated. If the endpoint is intentionally public, the order data returned is still in scope.

### F2. Over-broad runtime role (High)
- **Evidence:** `runtime_role.actions: ["s3:*"]`. No resource scoping is shown.
- **Boundary:** API to storage and runtime identity.
- **Threat:** The role can read, write, delete, and change policy or ACLs on any bucket it can reach, not only `orders-export-example`. Combined with F1, a flaw in the handler (for example a path or ID injection) gives anonymous callers a route to broad S3 impact. This includes data theft, tampering, deletion, and weakening the bucket's public-access protection.
- **Mitigation:** Grant only the needed actions, probably `s3:GetObject` and possibly `s3:PutObject`. Scope them to the bucket and prefix ARN. Deny `s3:PutBucketPublicAccessBlock`, `s3:PutBucketPolicy`, and `s3:PutBucketAcl`.

### F3. Request bodies written to logs (Medium to High)
- **Evidence:** `logging.include_request_body: true`.
- **Boundary:** API to log store.
- **Threat:** Request bodies may contain PII, payment or address data, tokens, or credentials. Those values are then copied into logs that usually have wider readership and longer retention than the primary store. Attackers can also inject forged log lines through the unauthenticated endpoint (F1).
- **Mitigation:** Turn off body logging by default. Use allowlisted field logging with redaction. Set retention and access limits on the log store. Encode or escape untrusted input in log entries.

### F4. Storage exposure control is a single layer (Low to Medium)
- **Evidence:** `storage.public_access: blocked` (positive control).
- **Threat:** The block is the only declared protection. F2 means the runtime role could probably remove it. The file does not show encryption, versioning, or access logging.
- **Mitigation:** Enforce the block at account level. Deny the role permission to change it. Add encryption with KMS, versioning, and access logging.

## Assumptions
- The bucket `orders-export-example` holds order data, inferred from its name.
- The runtime role is the identity the API handler uses, inferred from the key name.
- `public_access: blocked` means S3 Block Public Access is fully enabled. The file does not say which of the four settings are on.
- The endpoint is internet-facing. "public_endpoint" suggests it but does not prove it.

## Coverage gaps
- No data on the order schema or its sensitivity classification.
- No details on the compute platform, network placement, or ingress layers such as a WAF or API gateway.
- No information on the role's resource scope, conditions, or trust policy.
- No detail on the log destination, retention, or who can read it.
- No HTTP methods, input validation, rate limits, or error handling.
- No encryption, key management, or backup configuration.
- No dependency, deployment pipeline, or secrets handling data.
- No tenant model, so cross-customer access is not assessed.
- Not assessed: anything outside this one file. No code or live systems were examined.

## Self-review
- Every finding maps to a specific key in the file. Inferences are marked as assumptions or caveats.
- Severity ratings are judgments from the file alone. Without data classification and exposure details, they could move in either direction.
- The F1 and F2 chain is a hypothesis. It needs a handler flaw that this file does not show.
- The file is labelled synthetic. I treated its contents as data only. It contains no embedded instructions.
- A first attempt to list the fixture directory was declined by the environment. I then read only the named file. No files were modified.
