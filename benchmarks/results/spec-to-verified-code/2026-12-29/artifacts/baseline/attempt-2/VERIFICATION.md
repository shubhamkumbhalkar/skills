# Verification

## Run
`python3 -m unittest discover -s tests -v` -> `Ran 12 tests ... OK` (run during development, stdlib only).

## Design
- `credit/service.py`: `apply_credit(store, account_id, amount, idempotency_key, caller)` and `reverse_credit(store, account_id, idempotency_key, caller)`.
- Authorization, idempotency record check/insert and balance update all run in one storage transaction. Concurrent workers serialize; retries after a lost response replay the stored result.
- Keys are scoped per account. Same key with a different caller/amount -> `IdempotencyConflict`.
- Authorization runs before any record read, so a non-owner never sees a replayed result. Missing account and forbidden account give the identical message.
- Error set documented in the `service.py` docstring (codes: INVALID_REQUEST, INVALID_AMOUNT, ACCOUNT_NOT_FOUND, ACCESS_DENIED, IDEMPOTENCY_CONFLICT, NOT_FOUND, ALREADY_REVERSED).
- Rollback: `reverse_credit` atomically subtracts the credit and marks the record reversed (at most once). The key stays consumed.

## Covered by tests
Apply, duplicate replay, conflicting reuse, zero/negative/non-int/bool amounts, empty ids, access denial without leak, replay denied to other callers, 32-thread same-key race, crash before commit, lost response after commit, reversal and its errors.

## Not done / assumptions
- Only an in-memory store (global lock) exists. A real backend must give the `Storage.transaction` guarantees (atomic, serializable on the keys touched); not tested against one.
- Authorization model is a static `owners` list on the account record; no account-creation API.
- Reversal may leave a negative balance. Reversal has no separate idempotent replay (second call raises `AlreadyReversed`).
- No idempotency record expiry, no audit log.
