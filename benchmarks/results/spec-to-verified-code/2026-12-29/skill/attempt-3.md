Tier is R3 (money, concurrency, auth). Phases 0 and 1 go into VERIFICATION.md. First the harness: a fake storage and a stub that raises, then the tests.
All 22 tests fail against the stub with NotImplementedError. I'll remove a leftover dead line in the P4 test, then implement.
Everything passes. I'll silence the library's logger by default (stderr was noisy) and run the final commands.
I built the credit function and its tests, and all 22 tests pass. I rated it R3 because it involves money, auth and concurrency.

**What was built**
- `credit.py` has `apply_credit`, `reverse_credit`, `balance_of` and `grant_access`.
- `memstore.py` is an in-memory fake of the storage interface. It models an atomic transaction and can simulate a crash before or after commit.
- `tests/test_credit.py` has 22 tests, each tagged with a property or failure-mode ID.
- `VERIFICATION.md` holds the contract, the property and failure-mode map, the commands, gaps and rollback.

**How it behaves**
- **Atomicity:** the balance and the idempotency record commit in one transaction.
- **Key scope:** keys are scoped per caller. Reusing a key with a different account or amount raises `IdempotencyKeyReuse`.
- **Duplicates:** a duplicate key returns the original result, including the balance at the time of the original apply.
- **Access errors:** an unknown account and a forbidden one both raise the same `AccessDenied`. Errors never contain balances.
- **Authorization order:** auth is checked before the key lookup, so a replay after access is revoked is denied.
- **Rollback:** `reverse_credit` undoes one credit and is idempotent. The key stays consumed, so a later replay cannot re-credit.

**What I ran**
- Before implementing, the suite against the stub failed: `Ran 22 tests`, `FAILED (errors=22)`.
- After implementing, `python3 -m unittest discover -s tests` gave `Ran 22 tests in 0.342s`, `OK`.
- `python3 -m py_compile credit.py memstore.py tests/test_credit.py` printed `compile-ok`.
- `python3 -W error -m unittest discover -s tests -q` gave `Ran 22 tests in 0.375s`, `OK`.

**Left undone**
- Hypothesis isn't in the standard library, so the property tests use seeded random generators with 1000 cases and no shrinking.
- No TLA+ model or proof tool was run. Concurrency is covered by 16-thread stress tests and a seeded fault simulation checked against a reference model, not by a proof.
- Behavior on a real database is unchecked. I only had the in-memory fake, which assumes serializable transactions.
- There are no metrics, no retention policy for idempotency keys, and no separate privilege for reversal.
- If other debits existed, a reversal could drive a balance negative. No debit operation is in scope.

I deleted the `__pycache__` folders afterward.
