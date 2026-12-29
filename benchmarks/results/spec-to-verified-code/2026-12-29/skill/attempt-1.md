Phase 2: the tests come first, against the stub.
All 32 tests fail against the stub (30 errors, 2 failures). Phase 3 is the implementation.
The suite passes. Next I'll log the type of storage errors that get swallowed, and then run it repeatedly to check for flakiness.
I built `apply_credit` in Python 3 using only the standard library. All 32 tests pass.

**What was built**
- **Code layout:** the package is `credits/`. `service.py` has `apply_credit`, `errors.py` has the error set, and `store.py` has an in-memory store with optimistic transactions.
- **Idempotency:** the account balance update and the idempotency record are written in one transaction. A retry after a lost response, a worker crash or a concurrent worker finds the record and gets the original result back.
- **Scoping:** a key is scoped to account, caller and key. Reusing a key with a different amount raises `IdempotencyConflict`.
- **Access checks:** the access check runs before the record lookup, so a caller without access can't replay a key. Unknown accounts and no-access callers get the same `AccessDenied`.
- **Validation and errors:** amounts must be integers from 1 to 10^12 cents, and booleans, floats and zero are rejected. Errors are the documented set in `credits/errors.py`, and storage failures never leak internal messages.
- **Rollback:** `CreditConfig(enabled=False)` makes every call raise `CreditsDisabled` without touching storage.
- **Risk tier:** I treated this as R3, following skill.md.
- **Handoff:** `VERIFICATION.md` has the contract, the property and failure-mode mapping, the commands run, the gaps and the rollback.

**What I ran**
- **Stub phase:** `python3 -m unittest discover -s tests` against the stub failed all 32 tests (2 failures, 30 errors), so no test passed against the stub.
- **After implementation:** the same command passed, 32 tests OK. Five repeat runs and a run with `-W error` also passed, and `py_compile` was clean.
- **Concurrency checks:** 8 threads on the same key for 50 rounds, one deterministic interleaving where a competing worker commits first, and 200 seeded simulations with injected faults and lost responses.
- **Not run:** no build, linter or type checker is installed, so none was run.

**Not done**
- **Real store:** the code was only tested against the in-memory store. A real store has to provide the same atomic, conflict-detecting transactions.
- **Property testing:** the standard library has no Hypothesis, so the property tests use seeded random generators with 1000 cases and no shrinking.
- **Not run:** no TLA+ model or model checker, and no metrics (only structured log lines).
- **Not built:** idempotency records never expire, and there is no ACL or account management API.
- **Error handling:** any unexpected storage exception is treated as a retryable `StorageUnavailable`. The exception type is logged.

I removed the `__pycache__` directories after the last run.
