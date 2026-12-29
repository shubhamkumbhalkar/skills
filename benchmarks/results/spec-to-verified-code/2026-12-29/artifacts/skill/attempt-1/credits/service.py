"""apply_credit: apply a credit to one account at most once per idempotency key.

Storage layout (all reads and writes happen inside ONE transaction):
    acl:<account>                      -> list of caller ids with access
    acct:<account>                     -> {"balance": int}
    idem|<json [account, caller, key]> -> {"amount": int, "balance_after": int}
The idempotency record and the balance update commit atomically, so a crash can never
leave one without the other. A retry after a lost response finds the record and replays it.
"""
import hashlib
import json
import logging
import random
import time
from dataclasses import dataclass, field
from typing import Callable

from .errors import (AccessDenied, AccountNotFound, BalanceLimitExceeded, CreditError,
                     CreditsDisabled, IdempotencyConflict, InvalidRequest,
                     StorageUnavailable)
from .store import StorageError

MAX_AMOUNT = 10**12          # cents per request
MAX_BALANCE = 10**15         # cents per account
MAX_ID_LEN = 128

log = logging.getLogger("credits")


@dataclass(frozen=True)
class CreditConfig:
    enabled: bool = True              # kill switch / rollback flag: False -> CreditsDisabled
    max_attempts: int = 5             # transaction attempts per call (retry budget)
    base_delay: float = 0.01          # seconds, exponential backoff base
    max_delay: float = 0.5            # seconds, backoff cap
    sleep: Callable[[float], None] = time.sleep
    rng: random.Random = field(default_factory=random.Random)


@dataclass(frozen=True)
class CreditResult:
    account_id: str
    amount: int
    balance_after: int                       # balance right after the ORIGINAL application
    replayed: bool = field(default=False, compare=False)


def _text(value, name):
    if (not isinstance(value, str) or not value or len(value) > MAX_ID_LEN
            or any(ord(c) < 32 or ord(c) == 127 for c in value)):
        raise InvalidRequest(f"{name} must be a non-empty printable string up to {MAX_ID_LEN} chars")
    return value


def _validate(account_id, amount, key, caller):
    _text(account_id, "account_id"), _text(key, "idempotency_key"), _text(caller, "caller")
    if type(amount) is not int or not 0 < amount <= MAX_AMOUNT:
        raise InvalidRequest(f"amount must be an integer number of cents in 1..{MAX_AMOUNT}")


def _digest(key):
    return hashlib.sha256(key.encode()).hexdigest()[:12]


def apply_credit(store, account_id, amount, idempotency_key, caller, config=None):
    """Return CreditResult. Raises only subclasses of CreditError (see errors.py)."""
    config = config or CreditConfig()
    corr = _digest(idempotency_key) if isinstance(idempotency_key, str) else "invalid"
    try:
        if not config.enabled:
            raise CreditsDisabled("credits are disabled")
        _validate(account_id, amount, idempotency_key, caller)
        result = _run(store, account_id, amount, idempotency_key, caller, config)
    except CreditError as e:
        log.info("decision=reject code=%s corr=%s", e.code, corr)
        raise
    log.info("decision=%s corr=%s", "replay" if result.replayed else "applied", corr)
    return result


def _run(store, account_id, amount, key, caller, config):
    idem_key = "idem|" + json.dumps([account_id, caller, key])

    def txn(tx):
        # Authorization first, on every path, including replays.
        acl = tx.get(f"acl:{account_id}")
        if not isinstance(acl, list) or caller not in acl:
            raise AccessDenied("access denied")
        prior = tx.get(idem_key)
        if prior is not None:
            if prior["amount"] != amount:
                raise IdempotencyConflict("idempotency key was used with a different amount")
            return CreditResult(account_id, prior["amount"], prior["balance_after"], True)
        account = tx.get(f"acct:{account_id}")
        if account is None:
            raise AccountNotFound("account record not found")
        new_balance = account["balance"] + amount
        if new_balance > MAX_BALANCE:
            raise BalanceLimitExceeded("balance limit exceeded")
        tx.put(f"acct:{account_id}", {"balance": new_balance})
        tx.put(idem_key, {"amount": amount, "balance_after": new_balance})
        return CreditResult(account_id, amount, new_balance, False)

    attempts = max(1, config.max_attempts)
    for attempt in range(attempts):
        try:
            return store.transaction(txn)
        except CreditError:
            raise
        except Exception as e:  # conflict, StorageError, or anything unexpected: outcome unknown
            log.warning("decision=storage_error type=%s attempt=%d", type(e).__name__, attempt + 1)
            if attempt == attempts - 1:
                break
            cap = min(config.max_delay, config.base_delay * (2 ** attempt))
            config.sleep(config.rng.uniform(0, cap))  # full jitter
    # Never include the underlying message: it may carry internals.
    raise StorageUnavailable("storage unavailable; retry with the same idempotency key")
