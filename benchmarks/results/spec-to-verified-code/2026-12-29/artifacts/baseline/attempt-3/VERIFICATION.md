# Verification

Run: `python3 -m unittest discover -s tests -v` (stdlib only, Python 3).
Result at handoff: 11 tests, all OK.

## Design
- `credit/service.py`: `apply_credit`, `rollback_credit`, error set (documented in module docstring).
- `credit/storage.py`: storage contract plus `InMemoryStore` (serialized, atomic transactions, discards writes on exception).
- Authorization, idempotency lookup, balance update, and record write happen in one transaction, so a crash after commit leaves the record and a retry returns the original result.
- Idempotency records are keyed per (caller, key). Authorization runs before any stored result is returned.
- Unknown account and unauthorized caller raise the same `ACCESS_DENIED`, so existence and balance don't leak.
- Same key with different account/amount raises `IDEMPOTENCY_CONFLICT`.
- Rollback: `rollback_credit` reverses a credit once, is idempotent, and refuses (`INSUFFICIENT_BALANCE`) if balance would go negative. Replaying the original key after rollback does not re-credit.

## Covered by tests
Duplicate returns original result; bad amounts (0, negative, float, str, None, bool); bad ids; access denial and identical errors; no cross-caller replay; key conflict; 20 concurrent threads on one key; retry after committed-but-lost response; transaction atomicity; rollback and its errors.

## Not done / assumptions
- Access control is an ACL stored under `acl#<account>`; a real system would plug in its own authorizer.
- `InMemoryStore` serializes with a lock. A real store must give equivalent transaction isolation (or use conditional writes on the idempotency record).
- Real crash/process-kill and multi-process concurrency were simulated, not tested.
- No idempotency record expiry, no audit log, no currency handling, no int overflow limit.
