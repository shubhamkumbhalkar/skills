# Verification: apply_credit (apply account credit once)

Risk tier: R3 (money, authorization, concurrency, retries).
Language: Python 3, standard library only. Entry point: `credits.apply_credit`.

## Contract
- Input: `store`, `account_id`, `amount` (int cents, 1..10^12), `idempotency_key`, `caller`.
  IDs are non-empty printable strings up to 128 chars.
- Output: `CreditResult(account_id, amount, balance_after, replayed)`. A duplicate returns the
  original `balance_after` (never the current balance) and `replayed=True`. `replayed` is excluded from equality.
- Errors (only these escape, all `CreditError`): `InvalidRequest`, `AccessDenied`, `AccountNotFound`,
  `IdempotencyConflict`, `BalanceLimitExceeded`, `StorageUnavailable` (retryable, same key),
  `CreditsDisabled` (retryable). Definitions in `credits/errors.py`.
- Must never: apply a key twice, write on a rejected request, serve a replay to a caller without
  access, reveal a balance in an error or log, or leak storage internals in an error message.
- Narrower reading chosen: the idempotency scope is (account, caller, key). The same key on another
  account or by another caller is a separate request. Reusing a key with a different amount is an error.
- Unknown account and no-access return the same `AccessDenied`, so callers cannot probe for accounts.
- Storage layout: `acl:<acct>` list, `acct:<acct>` `{balance}`, `idem|<json>` record. Balance update and
  idempotency record are written in one transaction.

### Assumptions
- Store `transaction(fn)` is atomic and fails with a conflict if a key it read changed. CHECKED only against
  the bundled `InMemoryStore`. UNCHECKED against any real database.
- Caller identity is already authenticated by the layer above. UNCHECKED, out of scope.
- ACL entries are maintained elsewhere. UNCHECKED.

## Properties
P1 apply once, repeat returns original       -> test_P1_* (TestApplyOnce)
P2 duplicate returns original balance        -> test_P2_duplicate_returns_original_not_current_balance
P3 balance = initial + sum of distinct keys  -> test_P3_model_invariant_random_sequences (1000 random sequences)
P4 key scoped per account and per caller     -> test_P4_*
P5 same key, different amount is rejected    -> test_P5_key_reuse_with_different_amount_conflicts
P6 non-positive or non-int amount rejected, no write -> test_P6_* (1000 random negatives)
P7 no access is rejected with no write, unknown account is indistinguishable -> test_P7_*
P8 no balance in errors or logs              -> test_P8_no_balance_in_errors_or_logs
P9 replay needs current access               -> test_P9_*
P10 other accounts untouched                 -> test_P10_other_account_untouched
P11 concurrent same key applies once         -> test_P11_threads_same_key_apply_once (50 rounds x 8 threads), test_P11_deterministic_interleaving_competitor_commits_first
P12 concurrent distinct keys keep the sum    -> test_P12_threads_distinct_keys_sum_preserved
P13 commit then lost response is safe to retry -> test_P13_*
P14 only documented errors escape            -> test_P14_* (1000 random argument tuples)

## Failure modes
F1 empty, oversize, control-char, wrong-type IDs -> covered, test_F1
F2 max amount, balance limit                 -> covered, test_F2
F3 limit rejection does not burn the key     -> covered, test_F3
F4 ACL exists, account record missing        -> covered, test_F4
F5 storage down, bounded retries, no write   -> covered, test_F5
F6 conflict storm exhausts budget            -> covered, test_F6
F7 transient fault then success              -> covered, test_F7
F8 backoff jitter and cap                    -> covered, test_F8
F9 kill switch touches no storage            -> covered, test_F9
F10 random faults, lost responses, retries   -> covered, test_F10 (200 seeded simulations)
F11 clock skew                               -> not applicable, no clock use in the logic
F12 same key retried after a record has been expired -> ACCEPTED gap, records never expire here

## Commands run
Stub phase (before implementation):
$ python3 -m unittest discover -s tests          FAILED (failures=2, errors=30), 32 tests, all failing against the stub
After implementation:
$ python3 -m unittest discover -s tests -v       PASS, Ran 32 tests, OK
$ python3 -m unittest discover -s tests  (x5)    PASS each run, Ran 32 tests, OK (no flakiness seen)
$ python3 -W error -m unittest discover -s tests PASS, Ran 32 tests, OK
$ python3 -m py_compile credits/*.py tests/*.py  PASS
Run from the repo root. No build step, linter or type checker is installed, so none was run.

## Adversarial pass
- Replay as another caller: blocked, key includes caller and ACL is checked before the record is read (P7, P9).
- Revoked access then replay: denied (P9).
- Crash after commit: balance and record commit together, so a retry replays (P13).
- Two workers, same key: the loser's read set changes, it gets a conflict, retries and replays (P11).
- Key-separator collision: the record key is JSON-encoded, so `a|b` style IDs cannot collide.
- Error text and logs carry no balance and no storage messages. Logs use a SHA-256 prefix of the key as correlation ID.
- No sockets, files, or network are opened.

## Production readiness
- Retry budget: `max_attempts` (default 5), exponential backoff with full jitter, capped at `max_delay`.
- Retries are safe because every attempt carries the same key.
- Memory is bounded. One transaction per attempt and no queues.
- One log line per decision: `applied`, `replay`, `reject code=...`, `storage_error type=...`.
- Metrics: NOT implemented. Derive rate and error counts from the log lines, or add a hook at integration.
- Deploy window: new idempotency records are additive keys. Old code does not read them.

## Known gaps
- Only tested against the in-memory store. A real store must supply the same transaction semantics.
- No property-test library (Hypothesis is not stdlib). Seeded random generators run 1000 cases instead, and no shrinking.
- No TLA+ or model checker run. Concurrency is covered by threads plus deterministic interleaving and fault simulation.
- Idempotency records have no expiry or cleanup.
- Any unexpected exception from storage is treated as retryable `StorageUnavailable`, so a programming error in the store looks like an outage. The type name is logged.
- No ACL or account management API is provided.

## Rollback
`CreditConfig(enabled=False)` makes every call raise `CreditsDisabled` without touching storage. The change adds no
migration. Existing `acct:` records are only modified through new credits. Removing the library leaves
`idem|...` records behind, which are harmless.
