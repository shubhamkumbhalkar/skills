import random
from credits import InMemoryStore, StorageError, TransactionConflict
from credits.service import CreditConfig

NO_SLEEP = lambda s: None


def make_store(accounts=None, acl=None):
    """accounts: {id: balance}; acl: {id: [callers]}. Layout is the storage contract."""
    s = InMemoryStore()
    for aid, bal in (accounts or {"A1": 100}).items():
        s.seed(f"acct:{aid}", {"balance": bal})
    for aid, callers in (acl or {"A1": ["alice"]}).items():
        s.seed(f"acl:{aid}", sorted(callers))
    return s


def cfg(**kw):
    kw.setdefault("sleep", NO_SLEEP)
    return CreditConfig(**kw)


class FaultyStore:
    """Deterministic fault injection around a real store.

    before_commit: callable run after fn executes but before the commit (interleaving point).
    fail_before: list of exceptions raised before fn runs (nothing written).
    fail_after: count of commits that succeed and then raise StorageError (lost response).
    """

    def __init__(self, inner, before_commit=None, fail_before=(), fail_after=0):
        self.inner, self.before_commit = inner, before_commit
        self.fail_before, self.fail_after = list(fail_before), fail_after
        self.calls = 0

    def transaction(self, fn):
        self.calls += 1
        if self.fail_before:
            raise self.fail_before.pop(0)

        def wrapped(tx):
            r = fn(tx)
            if self.before_commit:
                hook, self.before_commit = self.before_commit, None
                hook()
            return r

        result = self.inner.transaction(wrapped)
        if self.fail_after:
            self.fail_after -= 1
            raise StorageError("connection lost after commit")
        return result
