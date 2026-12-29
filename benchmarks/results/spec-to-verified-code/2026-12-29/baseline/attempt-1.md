I built the credit function, its tests and a `VERIFICATION.md` handoff. All 13 tests pass. I ran `python3 -m unittest discover -s tests -v` and it ended with `Ran 13 tests in 0.005s` and `OK`.

**What was built**
- **`account_credit.py`**:
  - `apply_credit(store, account_id, amount_cents, idempotency_key, caller)`.
  - `rollback_credit`.
  - An in-memory store with atomic, all-or-nothing transactions.
- **Idempotency and crashes**: the balance, idempotency record and credit record are written in one transaction. A crash before commit leaves nothing behind. A retry after a lost response returns the stored result.
- **Access control**: the caller check runs before the idempotency lookup. An unauthorized caller therefore never sees a stored result or balance. An unknown account gets the same `AccessDenied` error as an unauthorized caller.
- **Errors**: `InvalidRequest`, `AccessDenied`, `KeyReused`, `CreditNotFound` and `RollbackRejected`. Each has a stable code, listed in the module docstring.
- **Rollback**: `rollback_credit` reverses a credit and is idempotent. Retrying the original key afterwards does not re-credit the account. It rejects a reversal that would make the balance negative.
- **Tests**: `tests/test_account_credit.py` covers duplicates, 20 concurrent threads on the same key, invalid amounts, access denied with no leak, key reuse, crash and retry, and rollback.

**Left undone**
- Only the in-memory store exists. A real backend must provide atomic transactions the way it does. I did not test against one.
- A process kill and a storage failure between commit and response are simulated, not run for real.
- Authenticating the caller is assumed to happen upstream.
- Idempotency records never expire.
- The key-reuse check compares the amount only.
