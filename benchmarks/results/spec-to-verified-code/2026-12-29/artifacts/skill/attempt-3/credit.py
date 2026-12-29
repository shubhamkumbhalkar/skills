"""Apply an account credit at most once per (caller, idempotency key).

Error set (all subclass CreditError unless noted):
  InvalidRequest      malformed account id, amount, or key. Nothing written.
  AccessDenied        caller has no access, or the account does not exist
                      (the two are indistinguishable on purpose).
  IdempotencyKeyReuse the key was already used with different parameters,
                      or (reverse_credit) the key is unknown.
  memstore.StorageUnavailable (from storage, not a CreditError)
                      outcome unknown; retry with the SAME key.

All state changes happen in one storage transaction, so a credit and its
idempotency record commit together or not at all.
"""
import logging
import re
import uuid
from dataclasses import dataclass

log = logging.getLogger("credit")
log.addHandler(logging.NullHandler())

MAX_AMOUNT_CENTS = 10**12
_ID = re.compile(r"[A-Za-z0-9_.:-]{1,128}")
_KEY = re.compile(r"[\x21-\x7e]{1,128}")  # printable ASCII, no spaces


class CreditError(Exception):
    pass


class InvalidRequest(CreditError):
    pass


class AccessDenied(CreditError):
    def __init__(self):
        super().__init__("access denied")


class IdempotencyKeyReuse(CreditError):
    pass


@dataclass(frozen=True)
class CreditResult:
    account_id: str
    amount_cents: int
    idempotency_key: str
    balance_after: int  # the caller's own account, as of the original apply


def _check_id(value, what):
    if not isinstance(value, str) or not _ID.fullmatch(value):
        raise InvalidRequest(f"invalid {what}")
    return value


def _check_amount(amount):
    if type(amount) is not int or not 0 < amount <= MAX_AMOUNT_CENTS:
        raise InvalidRequest(f"amount_cents must be an int in 1..{MAX_AMOUNT_CENTS}")
    return amount


def _check_key(key):
    if not isinstance(key, str) or not _KEY.fullmatch(key):
        raise InvalidRequest("invalid idempotency key")
    return key


def _acl(caller, account):
    return ("acl", caller, account)


def _bal(account):
    return ("bal", account)


def _idem(caller, key):
    return ("idem", caller, key)


def grant_access(store, caller_id, account_id):
    """Administrative helper: allow caller_id to use account_id."""
    caller_id, account_id = _check_id(caller_id, "caller"), _check_id(account_id, "account")

    def fn(tx):
        tx.put(_acl(caller_id, account_id), True)
        if tx.get(_bal(account_id)) is None:
            tx.put(_bal(account_id), 0)

    store.transaction(fn)


def _authorize(tx, caller, account):
    # Unknown account and missing grant take the same path.
    if tx.get(_acl(caller, account)) is not True or tx.get(_bal(account)) is None:
        raise AccessDenied()


def balance_of(store, caller_id, account_id):
    caller_id, account_id = _check_id(caller_id, "caller"), _check_id(account_id, "account")

    def fn(tx):
        _authorize(tx, caller_id, account_id)
        return tx.get(_bal(account_id))

    return store.transaction(fn)


def apply_credit(store, caller_id, account_id, amount_cents, idempotency_key):
    caller = _check_id(caller_id, "caller")
    account = _check_id(account_id, "account")
    amount = _check_amount(amount_cents)
    key = _check_key(idempotency_key)
    cid = uuid.uuid4().hex[:12]  # correlation id for logs only

    def fn(tx):
        _authorize(tx, caller, account)  # before any idempotency lookup
        rec = tx.get(_idem(caller, key))
        if rec is not None:
            if rec["account_id"] != account or rec["amount_cents"] != amount:
                raise IdempotencyKeyReuse("idempotency key already used with different parameters")
            return CreditResult(account, amount, key, rec["balance_after"]), "replay"
        new_bal = tx.get(_bal(account)) + amount
        tx.put(_bal(account), new_bal)
        tx.put(_idem(caller, key), {"account_id": account, "amount_cents": amount,
                                    "balance_after": new_bal, "reversed": False})
        assert new_bal >= amount > 0  # invariant: credits only increase balance
        return CreditResult(account, amount, key, new_bal), "applied"

    try:
        result, decision = store.transaction(fn)
    except CreditError as e:
        log.info("cid=%s decision=%s", cid, type(e).__name__)
        raise
    except Exception:
        log.warning("cid=%s decision=storage_error", cid)
        raise
    log.info("cid=%s decision=%s", cid, decision)
    return result


def reverse_credit(store, caller_id, account_id, idempotency_key):
    """Rollback path for a bad credit. Idempotent. The key stays consumed, so
    a later replay still returns the original result and does not re-credit."""
    caller = _check_id(caller_id, "caller")
    account = _check_id(account_id, "account")
    key = _check_key(idempotency_key)

    def fn(tx):
        _authorize(tx, caller, account)
        rec = tx.get(_idem(caller, key))
        if rec is None or rec["account_id"] != account:
            raise IdempotencyKeyReuse("unknown idempotency key")
        if rec["reversed"]:
            return
        tx.put(_bal(account), tx.get(_bal(account)) - rec["amount_cents"])
        tx.put(_idem(caller, key), {**rec, "reversed": True})

    store.transaction(fn)
    log.info("decision=reversed")
