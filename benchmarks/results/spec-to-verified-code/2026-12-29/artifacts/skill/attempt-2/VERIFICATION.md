# Verification: apply account credit once

Risk tier: R3 (money, authorization, concurrency, retries)

## Contract
- Call: `CreditService(store, authorizer, enabled).apply_credit(caller, account_id, amount_cents, idempotency_key)`.
- Output: frozen `CreditResult(account_id, idempotency_key, amount, balance_after)`. A duplicate returns the stored original, not the current balance.
- Errors (all `CreditError`): `InvalidRequest`, `AccessDenied`, `IdempotencyConflict`, `DependencyError`, `ServiceDisabled`.
- Amount is an int (not bool) in 1..10^12 cents. Ids and keys match `[A-Za-z0-9._-]{1,128}`.
- Must never: apply a (account, key) twice, change state on a rejected call, reveal any balance in an error, or return a result to a caller without access.
- Narrower readings chosen: the key is scoped per account. A malformed or missing caller is unauthenticated, so `AccessDenied` (changed from `InvalidRequest` during Phase 2/3 and the F8 test updated to match, in writing here). A nonexistent account returns `AccessDenied` so existence is not leaked. `DependencyError` means the outcome is unknown, so retry with the same key.

Assumptions: storage transactions are atomic and serializable (UNCHECKED against a real DB, checked against the in-memory fake). The authorizer is trusted and the caller identity is already authenticated (UNCHECKED, out of scope).

## Properties
P1 replay returns original, applies once -> test_P1, test_P1b
P2 balance = initial + sum of distinct keys -> test_P2 (1000 seeded random cases)
P3 non-positive / non-int / oversized amounts rejected, no change -> test_P3 (1000 cases)
P4 unauthorized: no mutation, no balance in error -> test_P4 (1000 cases)
P5 other accounts untouched -> test_P5
P6 balance never decreases -> test_P6 (1000 steps)
P7 result exposes only own account data -> test_P7
P8 key scoped per account -> test_P8

## Failure modes
F1 key reuse with a different amount -> covered, test_F1
F2 concurrent workers, same key -> covered, test_F2 (16 threads, barrier)
F3 concurrent distinct keys, lost update -> covered, test_F3
F4 crash after commit, then retry -> covered, test_F4
F5 storage failure before commit (atomicity) -> covered, test_F5
F6 another caller replays a key -> covered, test_F6
F7 unknown account -> covered, test_F7
F8 empty/oversized/malformed ids and keys, bad caller -> covered, test_F8
F9 max amount boundary -> covered, test_F9
F10 authorizer outage fails closed -> covered, test_F10
F11 kill switch -> covered, test_F11
F12 corrupt stored balance -> covered, test_F12
F13 clock skew: not applicable, no time used.
F14 balance overflow: accepted, Python ints are unbounded. A real store needs a cap.
F15 real DB isolation semantics: NOT covered, accepted. Only the in-memory lock fake was tested.

## Commands run
Phase 2, against the stub: `python3 -m unittest discover -s tests` -> `Ran 21 tests ... FAILED (errors=21)`
After implementing: `python3 -m unittest discover -s tests` -> `Ran 21 tests ... OK`. One P4/F8 contradiction surfaced and was fixed by the contract change above.
Flake check: that command 20 times -> `20 OK`.
`python3 -m py_compile credit.py store.py` -> compile-ok
No linter or type checker was run (none in the standard library).

## Known gaps
- Hypothesis is not allowed (stdlib only). Properties use seeded `random` generators with 1000 cases and no shrinking. No counterexamples were found, so none are pinned.
- Concurrency is checked with real threads on a lock-based fake, not a deterministic simulator or TLA+ model. The safety argument is that the idempotency record and balance are written in one transaction.
- No machine proof or bounded model check.
- Metrics are not implemented, only one log line per decision (account and key ids, no balances). Correlation ID is not threaded through.
- Retry/backoff is the caller's job. The service does no internal retries and has no timeouts of its own, because the storage layer owns them.
- Idempotency records never expire.

## Rollback
Set `enabled()` to return False. The service then raises `ServiceDisabled` and writes nothing. No code change or data migration is needed. Already-applied credits are kept as audit records, and a mistaken credit is fixed by a separate compensating adjustment outside this function. The stored layout (`balance:<acct>`, `idem:<acct>:<key>`) is new, so old and new code do not share data.
