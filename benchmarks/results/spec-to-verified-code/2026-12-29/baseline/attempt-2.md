I built `apply_credit` and a `reverse_credit` rollback path using only the Python standard library. The 12 tests pass; `python3 -m unittest discover -s tests -v` printed `Ran 12 tests in 0.006s` and `OK`. I removed `__pycache__` afterward.

**What was built**
- **Code:** it lives in `credit/` (`service.py` and `storage.py`), with tests in `tests/test_credit.py` and the handoff in `VERIFICATION.md`.
- **Exactly-once:** authorization, the idempotency check and the balance update run in one storage transaction. A duplicate key returns the original result with `replayed=True`.
- **Retries:** a retry after a lost response or a crash after commit replays the stored result. A crash before commit leaves nothing behind.
- **Key reuse:** reusing a key with a different amount or caller raises `IdempotencyConflict`.
- **Validation:** zero, negative, non-integer and boolean amounts raise `InvalidAmount`. Empty IDs, keys or callers raise `InvalidRequest`.
- **Access:** a missing account and an account the caller can't access give the same message, so balances and existence aren't exposed. Access is checked before any stored result is read.
- **Errors:** the error set is documented in the `service.py` docstring.
- **Rollback:** `reverse_credit` subtracts the credit and marks it reversed in one transaction, so it happens at most once. The original key stays used, so re-applying it replays the original result and doesn't credit again.

**Tested:** the tests cover each behaviour above, including a 32-thread race on one key that applies the credit once. They also simulate a crash before commit and a response lost after commit.

**Left undone or assumed**
- Only an in-memory store exists. A real backend would need atomic, serializable transactions, and I didn't test against one.
- Ownership is a static `owners` list on the account record, and there's no account-creation API.
- A reversal can leave the balance negative if the funds were already spent. A second reversal raises `AlreadyReversed` rather than replaying.
- There's no expiry for idempotency records and no audit log.
