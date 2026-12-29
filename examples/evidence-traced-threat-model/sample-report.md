# Sample Output: Evidence-Traced Threat Model

> Illustrative output for the synthetic fixture in `fixture/system.yaml`. This is not a live-system assessment.

Commit: `EXAMPLE-COMMIT`

## System summary

The fixture describes a public orders API, one export bucket, one runtime role, and request-body logging.

## Findings

| ID | Finding | Evidence | Severity | Confidence |
|---|---|---|---|---|
| TM-001 | The public order route has no authentication control. | `fixture/system.yaml:3-5` | High | High |
| TM-002 | The runtime role grants every S3 action instead of the operations needed by the service. | `fixture/system.yaml:9-10` | High | High |
| TM-003 | Request bodies may enter logs and expose fields supplied by callers. | `fixture/system.yaml:11-12` | Medium | High |

## Fix plan

### TM-001

Require authenticated callers and authorize access to the requested order in the handler. Add a negative test proving one user cannot read another user's order.

### TM-002

Replace `s3:*` with the exact bucket and object operations used by the export flow. Add a policy test that fails on wildcard actions.

### TM-003

Log request identifiers and decision metadata instead of request bodies. Add a test that sends a secret-like field and confirms it is absent from captured logs.

## Assumptions

- `ASSUMPTION`: The endpoint is reachable from the internet. The fixture names it public but contains no deployable network policy.
- `ASSUMPTION`: Order records contain customer data. The fixture does not define the payload.

## Coverage gaps

- No runtime network configuration
- No datastore schema
- No error paths
- No dependency manifest

## Self-review

- Findings: 3
- Findings with citations: 3
- Claims lacking source support: 0 observed claims
- Areas of lowest confidence: endpoint reachability and data sensitivity
