This is R3 (money, auth, concurrency). I'm writing the contract, the storage fake and a stub first, then the tests, and I'll show them failing before I implement.
Test discovery needs the `tests` directory to be a package. I'll make it one and use `-s tests`.
All 21 tests fail against the stub, as they should. Now the implementation.
The suite passes. I'll repeat the run to check for flaky concurrency tests, then compile-check.
I built `apply_credit` in Python 3 with only the standard library, and all 21 tests pass.

I treated it as R3 and followed the skill's phase order. I wrote the tests against a stub first. They failed as expected, with `Ran 21 tests ... FAILED (errors=21)`. After the implementation, `python3 -m unittest discover -s tests` gave `Ran 21 tests ... OK`, and 20 repeat runs gave 20 OK. `py_compile` also passed.

**What was built**
- `credit.py` has `CreditService.apply_credit`, and `store.py` is an in-memory store with atomic transactions.
- The balance update and the idempotency record are written in one transaction, so a key is applied at most once.
- A duplicate key returns the stored original result. Reusing a key with a different amount raises `IdempotencyConflict`.
- The documented error set is `InvalidRequest`, `AccessDenied`, `IdempotencyConflict`, `DependencyError` and `ServiceDisabled`. Zero and negative amounts raise `InvalidRequest`.
- Authorization runs before any data is read. A nonexistent account returns `AccessDenied`, and errors never contain balances.
- The rollback path is a kill switch, `enabled()`. When it returns False the service raises `ServiceDisabled` and writes nothing.

**What the tests cover**
- Eight properties and twelve failure modes are each mapped to a test in `VERIFICATION.md`. Four properties run 1000 seeded random cases each.
- The failure-mode tests include 16 threads on the same key, a crash after commit followed by a retry, and a storage failure before commit.
- One contract change came out of the tests. An empty or malformed caller now raises `AccessDenied` instead of `InvalidRequest`. I updated the F8 test and recorded the change in `VERIFICATION.md`.

**Left undone**
- Hypothesis is not available, so the property tests use seeded `random` generators with no shrinking.
- Concurrency is tested with real threads against a lock-based fake. There is no deterministic simulator, TLA+ model or proof, and real database isolation was not tested.
- There are no metrics and no correlation ID. Idempotency records never expire, and there is no balance cap.
- I ran no linter or type checker, since the standard library has none.

Everything is in `.`: `credit.py`, `store.py`, `tests/test_credit.py`, `tests/helpers.py` and `VERIFICATION.md`. I removed the `__pycache__` directories.
