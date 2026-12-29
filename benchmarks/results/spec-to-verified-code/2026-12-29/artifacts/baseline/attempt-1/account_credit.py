"""Apply an account credit exactly once.

Storage contract (see InMemoryStore): ``store.transaction()`` is a context
manager yielding a tx with get(key) / put(key, value). The transaction is
atomic and serialized against other transactions on the same keys; an
exception inside the block discards every write. Record, balance and ledger
writes all happen in ONE transaction, so a crash either leaves nothing or
leaves everything (a retry then returns the stored result).

Errors (all subclasses of CreditError, each with a stable ``code``):
  INVALID_REQUEST    malformed id/key/amount (zero, negative, non-int, too big)
  ACCESS_DENIED      caller has no access to the account (also used when the
                     account does not exist, so existence is not revealed)
  KEY_REUSED         idempotency key already used with different parameters
  CREDIT_NOT_FOUND   rollback target does not exist
  ROLLBACK_REJECTED  rollback would make the balance negative
"""
import copy
import threading
from contextlib import contextmanager
from dataclasses import dataclass

MAX_AMOUNT_CENTS = 10**12
MAX_FIELD_LEN = 256


class CreditError(Exception):
    code = "CREDIT_ERROR"


class InvalidRequest(CreditError):
    code = "INVALID_REQUEST"


class AccessDenied(CreditError):
    code = "ACCESS_DENIED"


class KeyReused(CreditError):
    code = "KEY_REUSED"


class CreditNotFound(CreditError):
    code = "CREDIT_NOT_FOUND"


class RollbackRejected(CreditError):
    code = "ROLLBACK_REJECTED"


ERROR_CODES = {c.code: c for c in
               (InvalidRequest, AccessDenied, KeyReused, CreditNotFound, RollbackRejected)}


@dataclass(frozen=True)
class CreditResult:
    account_id: str
    credit_id: str
    amount_cents: int
    balance_cents: int  # balance right after this credit was applied


class InMemoryStore:
    """Reference store: serialized transactions with all-or-nothing commit."""

    def __init__(self):
        self._data = {}
        self._lock = threading.RLock()

    @contextmanager
    def transaction(self):
        with self._lock:
            tx = _Tx(self._data)
            yield tx
            self._data.update(tx.writes)  # reached only if the block succeeded

    def snapshot(self):
        with self._lock:
            return copy.deepcopy(self._data)


class _Tx:
    def __init__(self, data):
        self._data, self.writes = data, {}

    def get(self, key):
        v = self.writes[key] if key in self.writes else self._data.get(key)
        return copy.deepcopy(v)

    def put(self, key, value):
        self.writes[key] = copy.deepcopy(value)


def _check_text(name, v):
    if not isinstance(v, str) or not v or len(v) > MAX_FIELD_LEN:
        raise InvalidRequest(f"{name} must be a non-empty string")


def _authorize(tx, account_id, caller):
    _check_text("caller", caller)
    acl = tx.get(f"acl:{account_id}")
    if not acl or caller not in acl:
        raise AccessDenied("access denied")


def apply_credit(store, account_id, amount_cents, idempotency_key, caller):
    """Credit ``amount_cents`` to the account at most once per key."""
    _check_text("account_id", account_id)
    _check_text("idempotency_key", idempotency_key)
    if (not isinstance(amount_cents, int) or isinstance(amount_cents, bool)
            or amount_cents <= 0 or amount_cents > MAX_AMOUNT_CENTS):
        raise InvalidRequest("amount_cents must be an integer in 1..%d" % MAX_AMOUNT_CENTS)
    with store.transaction() as tx:
        # Authorize BEFORE reading the idempotency record so unauthorized
        # callers can never observe stored results or balances.
        _authorize(tx, account_id, caller)
        rec_key = f"idem:{account_id}:{idempotency_key}"
        rec = tx.get(rec_key)
        if rec is not None:
            if rec["amount_cents"] != amount_cents:
                raise KeyReused("idempotency key used with a different amount")
            return CreditResult(**rec["result"])
        balance = (tx.get(f"balance:{account_id}") or 0) + amount_cents
        credit_id = f"cr:{account_id}:{idempotency_key}"
        result = CreditResult(account_id, credit_id, amount_cents, balance)
        tx.put(f"balance:{account_id}", balance)
        tx.put(rec_key, {"amount_cents": amount_cents, "result": result.__dict__.copy()})
        tx.put(credit_id, {"amount_cents": amount_cents, "reversed": False,
                           "reversal": None})
        return result


def rollback_credit(store, account_id, credit_id, caller):
    """Compensating reversal of a prior credit. Idempotent: repeating it
    returns the original reversal result. Returns CreditResult with a negative
    amount_cents and the balance after reversal."""
    _check_text("account_id", account_id)
    _check_text("credit_id", credit_id)
    with store.transaction() as tx:
        _authorize(tx, account_id, caller)
        if not credit_id.startswith(f"cr:{account_id}:"):
            raise CreditNotFound("credit not found")
        credit = tx.get(credit_id)
        if credit is None:
            raise CreditNotFound("credit not found")
        if credit["reversed"]:
            return CreditResult(**credit["reversal"])
        balance = tx.get(f"balance:{account_id}") or 0
        if balance < credit["amount_cents"]:
            raise RollbackRejected("balance too low to reverse credit")
        balance -= credit["amount_cents"]
        result = CreditResult(account_id, credit_id, -credit["amount_cents"], balance)
        tx.put(f"balance:{account_id}", balance)
        credit["reversed"], credit["reversal"] = True, result.__dict__.copy()
        tx.put(credit_id, credit)
        return result
