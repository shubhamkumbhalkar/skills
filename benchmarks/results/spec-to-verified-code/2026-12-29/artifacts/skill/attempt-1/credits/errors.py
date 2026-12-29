"""Documented error set. Callers can observe only these exceptions from apply_credit.

Messages never contain balances or any data about accounts other than the request's own IDs.
"""


class CreditError(Exception):
    """Base class. `code` is stable and safe to return to callers."""
    code = "CREDIT_ERROR"
    retryable = False


class InvalidRequest(CreditError):
    """Malformed account id, key, caller, or amount (not a positive int within limits)."""
    code = "INVALID_REQUEST"


class AccessDenied(CreditError):
    """Caller lacks access, or the account does not exist (indistinguishable on purpose)."""
    code = "ACCESS_DENIED"


class AccountNotFound(CreditError):
    """Caller has access but the account record is missing (data inconsistency)."""
    code = "ACCOUNT_NOT_FOUND"


class IdempotencyConflict(CreditError):
    """The key was already used by this caller on this account with a different amount."""
    code = "IDEMPOTENCY_CONFLICT"


class BalanceLimitExceeded(CreditError):
    """Applying the credit would push the balance above MAX_BALANCE."""
    code = "BALANCE_LIMIT_EXCEEDED"


class StorageUnavailable(CreditError):
    """Storage failed or kept conflicting. Outcome is unknown: retry with the SAME key."""
    code = "STORAGE_UNAVAILABLE"
    retryable = True


class CreditsDisabled(CreditError):
    """Kill switch is on. Nothing was read or written. Safe to retry later."""
    code = "CREDITS_DISABLED"
    retryable = True
