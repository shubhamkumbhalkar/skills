"""Apply an account credit at most once.

Error set (all subclass CreditError, each has a stable `code`):
  INVALID_REQUEST        malformed ids/key/caller
  INVALID_AMOUNT         amount not an int (bool excluded) or <= 0
  ACCESS_DENIED          caller lacks access, OR account does not exist
                         (same error so existence/balance is never leaked)
  IDEMPOTENCY_CONFLICT   key reused with different account/amount
  INSUFFICIENT_BALANCE   rollback would make balance negative
  ROLLBACK_NOT_FOUND     rollback of an unknown key
Storage failures propagate unchanged; retrying with the same key is safe.

Idempotency records are scoped per (caller, key), so one caller can neither
observe nor collide with another caller's keys. The authorization check runs
before any stored result is returned. Check + balance update + record write
occur in ONE storage transaction, so a crash after commit leaves a record and
a retry returns the original result.
"""
from dataclasses import dataclass


class CreditError(Exception):
    code = "CREDIT_ERROR"


class InvalidRequest(CreditError): code = "INVALID_REQUEST"
class InvalidAmount(CreditError): code = "INVALID_AMOUNT"
class AccessDenied(CreditError): code = "ACCESS_DENIED"
class IdempotencyConflict(CreditError): code = "IDEMPOTENCY_CONFLICT"
class InsufficientBalance(CreditError): code = "INSUFFICIENT_BALANCE"
class RollbackNotFound(CreditError): code = "ROLLBACK_NOT_FOUND"


@dataclass(frozen=True)
class CreditResult:
    account_id: str
    amount: int
    idempotency_key: str
    balance_after: int  # balance right after this credit, as originally returned
    rolled_back: bool = False


def _nonempty(v, name):
    if not isinstance(v, str) or not v or len(v) > 256:
        raise InvalidRequest(f"{name} must be a non-empty string (<=256 chars)")


def _validate(account_id, key, caller):
    _nonempty(account_id, "account_id")
    _nonempty(key, "idempotency_key")
    _nonempty(caller, "caller")


def _authorize(tx, caller, account_id):
    """Account is readable only if caller is in its ACL. Unknown accounts and
    unauthorized callers get the identical error."""
    acct = tx.get(f"acct#{account_id}")
    acl = tx.get(f"acl#{account_id}") or []
    if acct is None or caller not in acl:
        raise AccessDenied("access denied")
    return acct


def _to_result(rec):
    return CreditResult(rec["account_id"], rec["amount"], rec["key"],
                        rec["balance_after"], rec.get("rolled_back", False))


def apply_credit(store, account_id, amount_cents, idempotency_key, caller):
    _validate(account_id, idempotency_key, caller)
    if isinstance(amount_cents, bool) or not isinstance(amount_cents, int) or amount_cents <= 0:
        raise InvalidAmount("amount must be a positive integer number of cents")

    def txn(tx):
        acct = _authorize(tx, caller, account_id)
        rkey = f"idem#{caller}#{idempotency_key}"
        existing = tx.get(rkey)
        if existing is not None:
            if existing["account_id"] != account_id or existing["amount"] != amount_cents:
                raise IdempotencyConflict("key already used with different parameters")
            return _to_result(existing)
        new_balance = acct["balance"] + amount_cents
        tx.put(f"acct#{account_id}", {**acct, "balance": new_balance})
        rec = {"account_id": account_id, "amount": amount_cents, "key": idempotency_key,
               "balance_after": new_balance, "rolled_back": False}
        if not tx.put_if_absent(rkey, rec):  # defense in depth
            raise IdempotencyConflict("concurrent duplicate")
        return _to_result(rec)

    return store.transaction(txn)


def rollback_credit(store, account_id, idempotency_key, caller):
    """Reverse a previously applied credit. Idempotent: repeating returns the
    same result without a second reversal. Re-applying the same key afterwards
    returns the original result and does NOT credit again."""
    _validate(account_id, idempotency_key, caller)

    def txn(tx):
        acct = _authorize(tx, caller, account_id)
        rkey = f"idem#{caller}#{idempotency_key}"
        rec = tx.get(rkey)
        if rec is None or rec["account_id"] != account_id:
            raise RollbackNotFound("no such credit")
        if rec["rolled_back"]:
            return _to_result(rec)
        if acct["balance"] < rec["amount"]:
            raise InsufficientBalance("balance too low to reverse credit")
        tx.put(f"acct#{account_id}", {**acct, "balance": acct["balance"] - rec["amount"]})
        rec["rolled_back"] = True
        tx.put(rkey, rec)
        return _to_result(rec)

    return store.transaction(txn)
