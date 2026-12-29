import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from store import InMemoryStore
from credit import CreditService

ACL = {"alice": {"acct-1"}, "bob": {"acct-2"}, "both": {"acct-1", "acct-2"}}


def authorizer(caller, account):
    return account in ACL.get(caller, set())


def make(balances=None, store_cls=InMemoryStore, **kw):
    bal = balances if balances is not None else {"acct-1": 100, "acct-2": 500}
    store = store_cls({f"balance:{k}": v for k, v in bal.items()})
    return CreditService(store, authorizer, **kw), store


def balance(store, acct):
    return store.read(f"balance:{acct}")


class CrashAfterCommit(InMemoryStore):
    armed = 0
    def _after_commit(self):
        if self.armed:
            self.armed -= 1
            raise RuntimeError("process died after commit")


class CrashBeforeCommit(InMemoryStore):
    armed = 0
    def _before_commit(self):
        if self.armed:
            self.armed -= 1
            raise RuntimeError("storage failed before commit")
