"""Apply an account credit at most once per (account, idempotency key).

Error set (all subclass CreditError):
  InvalidRequest       malformed id/key/amount (zero, negative, non-int, > MAX_AMOUNT_CENTS)
  AccessDenied         caller lacks access, or account does not exist (indistinguishable)
  IdempotencyConflict  key already used with a different amount
  DependencyError      storage or authorizer failed; outcome of this call is unknown,
                       retry with the SAME key
  ServiceDisabled      kill switch is off (rollback path)
"""
import logging
import re
from dataclasses import dataclass

log = logging.getLogger("credit")

MAX_AMOUNT_CENTS = 10**12
_TOKEN = re.compile(r"[A-Za-z0-9._\-]{1,128}\Z")


class CreditError(Exception):
    pass


class InvalidRequest(CreditError):
    pass


class AccessDenied(CreditError):
    pass


class IdempotencyConflict(CreditError):
    pass


class DependencyError(CreditError):
    pass


class ServiceDisabled(CreditError):
    pass


@dataclass(frozen=True)
class CreditResult:
    account_id: str
    idempotency_key: str
    amount: int
    balance_after: int


def _token(value, what):
    if not isinstance(value, str) or not _TOKEN.match(value):
        raise InvalidRequest(f"invalid {what}")
    return value


def _amount(value):
    if type(value) is not int or not 0 < value <= MAX_AMOUNT_CENTS:
        raise InvalidRequest(f"amount must be an integer in 1..{MAX_AMOUNT_CENTS} cents")
    return value


class CreditService:
    """store: has transaction() context manager yielding get/put.
    authorizer: (caller, account_id) -> bool.
    enabled: () -> bool kill switch; flip it off to roll back with no code change."""

    def __init__(self, store, authorizer, enabled=lambda: True):
        self._store, self._authorize, self._enabled = store, authorizer, enabled

    def apply_credit(self, caller, account_id, amount_cents, idempotency_key):
        if not self._enabled():
            raise ServiceDisabled("credits are disabled")
        if not isinstance(caller, str) or not _TOKEN.match(caller):
            raise AccessDenied("access denied")  # unauthenticated
        account_id = _token(account_id, "account_id")
        key = _token(idempotency_key, "idempotency_key")
        amount = _amount(amount_cents)

        # Authorize before touching any data, including idempotency records.
        try:
            allowed = self._authorize(caller, account_id) is True
        except Exception:
            log.error("decision=authz_unavailable account=%s key=%s", account_id, key)
            raise DependencyError("authorization unavailable") from None
        if not allowed:
            log.warning("decision=denied caller=%s account=%s key=%s", caller, account_id, key)
            raise AccessDenied("access denied")

        bal_key, idem_key = f"balance:{account_id}", f"idem:{account_id}:{key}"
        try:
            with self._store.transaction() as txn:
                prior = txn.get(idem_key)
                if prior is not None:
                    if prior.amount != amount:
                        log.warning("decision=conflict account=%s key=%s", account_id, key)
                        raise IdempotencyConflict("idempotency key reused with a different amount")
                    log.info("decision=replay account=%s key=%s", account_id, key)
                    return prior
                balance = txn.get(bal_key)
                if balance is None:
                    raise AccessDenied("access denied")
                if type(balance) is not int or balance < 0:
                    raise DependencyError("stored balance is invalid")
                result = CreditResult(account_id, key, amount, balance + amount)
                assert result.balance_after > balance  # monotonic invariant
                txn.put(bal_key, result.balance_after)
                txn.put(idem_key, result)  # same transaction: both or neither
                log.info("decision=applied account=%s key=%s", account_id, key)
                return result
        except CreditError:
            raise
        except Exception:
            log.error("decision=storage_error account=%s key=%s", account_id, key)
            raise DependencyError("storage failure; retry with the same key") from None
