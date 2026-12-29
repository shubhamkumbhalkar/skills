"""Apply an account credit exactly once, with a rollback (reversal) path.

Storage keys:
  acct:<account_id>        {"balance": int, "owners": [caller, ...]}
  idem:<account_id>:<key>  {"caller", "amount", "balance_after", "reversed"}

Everything for one request happens in ONE transaction: authorization,
idempotency check, record insert, and balance update. Concurrent workers or
retries therefore see either no record (and apply) or the committed record
(and replay it). A crash after commit is safe: the retry replays the stored
result. A crash before commit leaves nothing behind.

Idempotency keys are scoped per account. Reusing a key with a different
caller or amount raises IdempotencyConflict.

Errors (all subclass CreditError, each has a stable `code`):
  InvalidRequest      bad types / empty ids or key       INVALID_REQUEST
  InvalidAmount       amount <= 0 or not an int          INVALID_AMOUNT
  AccountNotFound     unknown account OR caller lacks    ACCOUNT_NOT_FOUND
                      access (same error, so existence
                      and balances are never revealed)
  AccessDenied        subclass of AccountNotFound; the   ACCESS_DENIED
                      code is kept distinct only for
                      logging, message is identical
  IdempotencyConflict key reused with different params   IDEMPOTENCY_CONFLICT
  NotFound            reversal of unknown key            NOT_FOUND
  AlreadyReversed     credit already rolled back         ALREADY_REVERSED
"""
from dataclasses import dataclass


class CreditError(Exception):
    code = "CREDIT_ERROR"


class InvalidRequest(CreditError):
    code = "INVALID_REQUEST"


class InvalidAmount(CreditError):
    code = "INVALID_AMOUNT"


class AccountNotFound(CreditError):
    code = "ACCOUNT_NOT_FOUND"


class AccessDenied(AccountNotFound):
    code = "ACCESS_DENIED"


class IdempotencyConflict(CreditError):
    code = "IDEMPOTENCY_CONFLICT"


class NotFound(CreditError):
    code = "NOT_FOUND"


class AlreadyReversed(CreditError):
    code = "ALREADY_REVERSED"


_DENIED_MSG = "account not found or access denied"


@dataclass(frozen=True)
class CreditResult:
    account_id: str
    idempotency_key: str
    amount: int
    balance_after: int  # balance right after this credit was first applied
    replayed: bool = False


def _check_str(name, v):
    if not isinstance(v, str) or not v:
        raise InvalidRequest(f"{name} must be a non-empty string")


def _authorize(tx, account_id, caller):
    acct = tx.get(f"acct:{account_id}")
    if acct is None or caller not in acct["owners"]:
        raise AccessDenied(_DENIED_MSG)  # identical for missing and forbidden
    return acct


def apply_credit(store, account_id, amount, idempotency_key, caller):
    _check_str("account_id", account_id)
    _check_str("idempotency_key", idempotency_key)
    _check_str("caller", caller)
    if isinstance(amount, bool) or not isinstance(amount, int) or amount <= 0:
        raise InvalidAmount("amount must be a positive integer number of cents")

    def txn(tx):
        acct = _authorize(tx, account_id, caller)  # before any record is read
        rec_key = f"idem:{account_id}:{idempotency_key}"
        rec = tx.get(rec_key)
        if rec is not None:
            if rec["caller"] != caller or rec["amount"] != amount:
                raise IdempotencyConflict("key reused with different request")
            return CreditResult(account_id, idempotency_key, rec["amount"],
                                rec["balance_after"], replayed=True)
        acct["balance"] += amount
        tx.put(f"acct:{account_id}", acct)
        tx.put(rec_key, {"caller": caller, "amount": amount,
                         "balance_after": acct["balance"], "reversed": False})
        return CreditResult(account_id, idempotency_key, amount, acct["balance"])

    return store.transaction(txn)


def reverse_credit(store, account_id, idempotency_key, caller):
    """Roll back a previously applied credit. Returns the new balance.

    Atomic with the reversed flag, so it happens at most once; a repeat raises
    AlreadyReversed. May leave the balance negative if funds were spent.
    The original key stays consumed: re-applying it replays the original
    result and does not credit again."""
    _check_str("account_id", account_id)
    _check_str("idempotency_key", idempotency_key)
    _check_str("caller", caller)

    def txn(tx):
        acct = _authorize(tx, account_id, caller)
        rec_key = f"idem:{account_id}:{idempotency_key}"
        rec = tx.get(rec_key)
        if rec is None:
            raise NotFound("no credit with that idempotency key")
        if rec["reversed"]:
            raise AlreadyReversed("credit already reversed")
        acct["balance"] -= rec["amount"]
        rec["reversed"] = True
        tx.put(f"acct:{account_id}", acct)
        tx.put(rec_key, rec)
        return acct["balance"]

    return store.transaction(txn)
