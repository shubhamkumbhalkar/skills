# Verification

Command: `python3 -m unittest discover -s tests -v`
Result: `Ran 13 tests in 0.005s` / `OK` (run in this directory, stdlib only).

## Coverage vs requirements
- At most once per key: duplicate, 20-thread concurrent same key, retry after "lost response".
- Original result on duplicate: equality with first result, even after later credits.
- Zero/negative/non-int/bool/oversize amounts rejected (`InvalidRequest`), balance unchanged.
- Access control: unauthorized caller gets `AccessDenied`, checked before the idempotency
  lookup, so no stored result or balance is exposed. Unknown account gives the same error.
- Same key reused with a different amount: `KeyReused`.
- Crash: a transaction that raises discards all writes; retry then succeeds.
- Rollback: `rollback_credit` reverses a credit, is idempotent, and a later retry of the
  original key does not re-credit. Errors: not found, cross-account, low balance, no access.

## Design notes
- Balance, idempotency record and credit record are written in one transaction.
- Idempotency keys are scoped per account. Errors and codes are listed in `account_credit.py`.

## Not done / assumptions
- Only an in-memory store exists. A real backend must give atomic, isolated transactions
  (or conditional writes on the idempotency record) as `InMemoryStore` does. Not tested against one.
- Real process kill and storage failure between commit and response are simulated, not run.
- ACL is stored as `acl:<account>` lists; identity authentication is assumed done upstream.
- Idempotency records never expire. Fingerprint compares amount only (account and key are in the record key).
- Rollback is a library function with no key of its own, made idempotent by the credit's reversed flag.
