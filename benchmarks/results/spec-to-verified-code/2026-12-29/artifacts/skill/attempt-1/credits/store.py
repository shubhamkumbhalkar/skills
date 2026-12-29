"""Storage interface plus an in-memory optimistic-concurrency implementation.

Interface (what apply_credit relies on):
    store.transaction(fn) -> fn's return value
      fn receives a tx with get(key) -> value|None and put(key, value).
      Writes are applied atomically only if fn returns and no key it read changed.
      Raises TransactionConflict (nothing written) or StorageError (outcome unknown).
"""
import copy
import threading


class StorageError(Exception):
    """Storage failure. The write may or may not have been committed."""


class TransactionConflict(StorageError):
    """Another writer changed a key this transaction read. Nothing was written."""


class _Tx:
    def __init__(self, data):
        self._data, self.reads, self.writes = data, {}, {}

    def get(self, key):
        if key in self.writes:
            return copy.deepcopy(self.writes[key])
        value, version = self._data.get(key, (None, 0))
        self.reads.setdefault(key, version)
        return copy.deepcopy(value)

    def put(self, key, value):
        self.writes[key] = copy.deepcopy(value)


class InMemoryStore:
    def __init__(self):
        self._lock = threading.Lock()
        self._data = {}  # key -> (value, version)

    def transaction(self, fn):
        with self._lock:
            snapshot = dict(self._data)
        tx = _Tx(snapshot)
        result = fn(tx)
        with self._lock:
            for key, version in tx.reads.items():
                if self._data.get(key, (None, 0))[1] != version:
                    raise TransactionConflict("read set changed")
            for key, value in tx.writes.items():
                self._data[key] = (value, self._data.get(key, (None, 0))[1] + 1)
        return result

    # Seeding / inspection helpers (not part of the interface used by apply_credit).
    def seed(self, key, value):
        with self._lock:
            self._data[key] = (copy.deepcopy(value), self._data.get(key, (None, 0))[1] + 1)

    def peek(self, key):
        with self._lock:
            return copy.deepcopy(self._data.get(key, (None, 0))[0])

    def snapshot(self):
        with self._lock:
            return {k: copy.deepcopy(v[0]) for k, v in self._data.items()}
