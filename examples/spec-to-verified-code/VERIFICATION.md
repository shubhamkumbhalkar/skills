# Sample Output: Verification Handoff

> Illustrative output for an idempotent account-credit operation. No live system or customer data is represented.

## Verification: Apply account credit once

Risk tier: R3

## Contract

Input is an account ID, positive amount in cents, and caller-generated idempotency key. The operation either applies the credit once and returns the resulting balance, returns the prior result for a duplicate key, or returns a documented validation, authorization, conflict, or dependency error. It must never apply one key twice or expose another account's balance.

## Properties

| ID | Property | Evidence |
|---|---|---|
| P1 | One idempotency key changes the balance at most once. | `test_apply_credit_idempotent`, 2,000 generated sequences |
| P2 | The total balance change equals the sum of unique accepted credits. | `test_balance_conservation`, 2,000 generated sequences |
| P3 | A caller cannot credit or read an unauthorized account. | `test_authorization_denied` |
| P4 | Invalid, zero, and negative amounts leave state unchanged. | `test_invalid_amounts`, 1,000 generated values |

## Failure modes

| ID | Failure mode | Result |
|---|---|---|
| F1 | Duplicate request after timeout | Covered by P1 and stored result replay |
| F2 | Two callers use the same key concurrently | Covered by conditional insert and deterministic concurrency test |
| F3 | Process dies after persistence but before response | Covered by replay test against stored result |
| F4 | Downstream store exceeds timeout | Covered by timeout-budget test, no retry on unknown write result |
| F5 | Clock skew | Accepted because correctness does not depend on wall-clock ordering |

## Commands run

```text
$ pytest -q
PASS, 38 tests

$ pytest -q tests/property --hypothesis-seed=20261228
PASS, 4 properties, 7,000 generated cases

$ python tests/concurrency_model.py
PASS, 10,000 schedules, no duplicate application
```

The commands above are sample output. Run and replace them with real results before using this handoff in a code review.

## Known gaps

- The sample does not test regional failover.
- Store throttling is modeled as an error, not against a live dependency.

## Rollback

Set `account.credit.v2=false` to route new requests to the prior implementation. Both versions read the same idempotency records, so rollback requires no data rewrite.
