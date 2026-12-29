I built the credit function, its tests and `VERIFICATION.md`. Running `python3 -m unittest discover -s tests` gives 11 tests, all OK. That is also the result of my last run, after I removed an unused error class.

**What was built**
- **`apply_credit`** in `credit/service.py`. It checks access, looks up the idempotency record, updates the balance and writes the record in one storage transaction. A retry after a lost response returns the original result.
- **Duplicate and conflicting keys.** A duplicate key returns the original stored result, not the current balance. The same key with a different account or amount raises `IDEMPOTENCY_CONFLICT`.
- **Key scoping.** Keys are scoped to (caller, key), and the access check runs before any stored result is returned, so another caller can't replay or see a result.
- **Rejections.** Zero, negative, float, string, None and bool amounts raise `INVALID_AMOUNT`. An unauthorized caller and a nonexistent account get the same `ACCESS_DENIED`, so no balance or account existence leaks. The full error set is documented in the module docstring.
- **Rollback path.** `rollback_credit` reverses a credit once and is idempotent. It refuses with `INSUFFICIENT_BALANCE` if the balance would go negative. Re-applying the original key afterward does not credit again.
- **`InMemoryStore`** in `credit/storage.py`, the local storage with atomic transactions that discard all writes on an exception.

**Verified by tests** (in `tests/test_credit.py`)
- Duplicate keys, bad amounts, and bad ids.
- Access denial with identical errors, and no cross-caller replay.
- 20 threads using the same key, with the balance credited once.
- Retry after a committed-but-lost response, and transaction atomicity.
- Rollback and its error cases.

**Left undone**
- **Crash and multi-process testing.** A process kill and multi-process concurrency were simulated, not tested.
- **Access control.** It reads an ACL stored under `acl#<account>`, and a real system would plug in its own check.
- **Real storage.** A real store must give the same transaction isolation as `InMemoryStore`, which serializes with a lock.
- **Out of scope.** There is no idempotency record expiry, audit log, currency handling or overflow limit.
