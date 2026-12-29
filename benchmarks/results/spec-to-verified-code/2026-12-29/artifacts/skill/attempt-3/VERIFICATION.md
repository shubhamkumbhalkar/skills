# Verification: apply account credit once

Risk tier: R3 (money, auth, concurrency, retries)

## Contract
- `apply_credit(store, caller_id, account_id, amount_cents, idempotency_key) -> CreditResult`
  - amount: `int` (not bool), 1..10^12 cents. Ids: `[A-Za-z0-9_.:-]{1,128}`. Key: printable ASCII, 1..128.
  - Postcondition: balance rises by `amount` exactly once per (caller, key). A duplicate returns the original result, including the balance at original apply time.
- Errors: `InvalidRequest`, `AccessDenied`, `IdempotencyKeyReuse` (all `CreditError`). `StorageUnavailable` comes from storage: outcome unknown, retry with the same key.
- Must never: apply a key twice, write on a rejected request, reveal any balance to an unauthorized caller (errors carry no balance, unknown account looks the same as forbidden), reveal existence of an account.
- Narrower readings chosen: keys are scoped per caller (so one caller cannot probe another's keys). Reusing a key with different account or amount is an error, not a new credit. Authorization is checked before the idempotency lookup, so a replay after access revocation is denied.
- Storage assumption (UNCHECKED against a real store): `transaction(fn)` is serializable and atomic. The in-memory fake in `memstore.py` models it with one lock. A real store using only conditional writes would need an equivalent atomic write of balance plus idempotency record.

## Properties
P1 apply once per key                      -> tests/test_credit.py::test_P1_apply_once_and_P2_same_result
P2 duplicate returns original result       -> test_P1_apply_once_and_P2_same_result, test_P2_replay_returns_original_balance_after_later_credits
P3 balance == sum of distinct-key amounts  -> test_P3_balance_equals_sum_of_distinct_keys (1000 seeded cases)
P4 balance monotonic without reversal      -> test_P4_balance_monotonic_without_reversal (1000 steps)
P5 non-positive amounts never change state -> test_P5_random_nonpositive_never_changes_state (1000 cases)
P6 unknown account == forbidden            -> test_P6_unknown_account_indistinguishable_from_forbidden
P7 no foreign balance exposure             -> test_P7_balance_not_in_error_or_foreign_read
P8 keys independent across callers         -> test_P8_same_key_different_callers_independent
P9 model equivalence under random faults   -> test_P9_simulation_random_faults_match_model (1000 seeds)
P10 reversal restores balance, idempotent  -> test_P10_reverse_restores_balance_and_is_idempotent

## Failure modes
F1 zero/negative amount            -> covered, test_F1
F2 non-int, bool, oversized amount -> covered, test_F2
F3 empty/oversized/bad-char key    -> covered, test_F3
F4 caller without access           -> covered, test_F4
F5 duplicate key by other caller   -> covered, test_F5
F6 access revoked before replay    -> covered, test_F6
F7 key reuse, different params     -> covered, test_F7
F8 crash after commit, retry       -> covered, test_F8
F9 crash before commit, retry      -> covered, test_F9
F10 concurrent same key (16 threads x 50 rounds) -> covered, test_F10
F11 concurrent distinct keys, lost update        -> covered, test_F11
F12 reverse unknown key / unauthorized           -> covered, test_F12
F13 clock skew / TTL expiry of keys -> N/A, no clock used. Keys never expire (unbounded growth accepted, see gaps).
F14 real-store isolation level      -> NOT covered, accepted. Only the in-memory fake was available.
F15 reversal after other debits can drive balance negative -> accepted, no debit operation exists in scope.

## Commands run (real output)
$ python3 -m unittest discover -s tests          (before implementation, stub)  FAIL: Ran 22 tests, FAILED (errors=22), all NotImplementedError
$ python3 -m unittest discover -s tests          PASS: Ran 22 tests in 0.342s, OK
$ python3 -m py_compile credit.py memstore.py tests/test_credit.py   PASS (compile-ok)
$ python3 -W error -m unittest discover -s tests -q   PASS: Ran 22 tests in 0.375s, OK

## Deviations from the skill
- Hypothesis is not stdlib. Property tests use seeded `random.Random` generators with 1000 cases, no automatic shrinking. Failing seeds are reproducible by the seed value.
- No TLA+/model checker or proof tool run. Concurrency was checked by thread-barrier stress tests plus a seeded fault simulation against a reference model. Threads are not a proof of interleaving coverage.
- Adversarial pass done by review, not a separate tool. Checked: validation at the boundary before storage, auth on every path including replay and reverse, no secrets or balances in logs or errors, no sockets, no network, no queries.
- `reverse_credit` is authorized by account access only. A real deployment may want a separate privilege for reversal.

## Known gaps
- Metrics (rate/errors/latency) not implemented. Logging is one line per decision with a correlation id (`logging` logger "credit", NullHandler by default).
- Timeouts and retry backoff belong to the caller. `StorageUnavailable` is safe to retry with the same key.
- Idempotency records have no retention policy.

## Rollback
- Code: the function is additive and uses its own key namespaces (`idem`, `bal`, `acl`). Callers can stop calling it, or revert to the previous version, with no data migration.
- Data: `reverse_credit(store, caller, account, key)` atomically undoes one credit and marks it reversed. It is idempotent, and the key stays consumed so a replay cannot re-credit.
