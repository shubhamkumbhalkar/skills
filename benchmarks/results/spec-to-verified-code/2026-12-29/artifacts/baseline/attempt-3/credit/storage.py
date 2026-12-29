"""Storage interface and an in-memory implementation for local use/tests.

Interface (duck-typed): store.transaction(fn) runs fn(tx) atomically and
commits only if fn returns; any exception discards all writes.
tx.get(key) -> value|None, tx.put(key, value), tx.put_if_absent(key, value) -> bool.
"""
import copy
import threading


class _Tx:
    def __init__(self, data):
        self._d = data

    def get(self, key):
        v = self._d.get(key)
        return copy.deepcopy(v)

    def put(self, key, value):
        self._d[key] = copy.deepcopy(value)

    def put_if_absent(self, key, value):
        if key in self._d:
            return False
        self._d[key] = copy.deepcopy(value)
        return True


class InMemoryStore:
    def __init__(self):
        self._data = {}
        self._lock = threading.Lock()

    def transaction(self, fn):
        with self._lock:  # serializable
            work = copy.deepcopy(self._data)
            result = fn(_Tx(work))
            self._data = work  # commit
            return result

    def read(self, key):
        with self._lock:
            return copy.deepcopy(self._data.get(key))

    def seed_account(self, account_id, balance=0):
        self.transaction(lambda tx: tx.put(f"acct#{account_id}", {"balance": balance}))
