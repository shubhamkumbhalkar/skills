"""In-memory stand-in for the storage interface (reads, transactions).

Transactions are serialized by one lock and commit atomically or not at all.
Fault hooks simulate a crash before commit or after commit.
"""
import threading


class StorageUnavailable(Exception):
    """Storage failed; the caller may retry with the same idempotency key."""


class _Txn:
    def __init__(self, data):
        self._data = data
        self.writes = {}

    def get(self, key, default=None):
        return self.writes.get(key, self._data.get(key, default))

    def put(self, key, value):
        self.writes[key] = value


class MemoryStore:
    def __init__(self):
        self._data = {}
        self._lock = threading.Lock()
        self.crash_before_commit = 0   # next N transactions abort, nothing written
        self.crash_after_commit = 0    # next N transactions commit, then raise

    def get(self, key, default=None):
        with self._lock:
            return self._data.get(key, default)

    def seed(self, key, value):
        with self._lock:
            self._data[key] = value

    def transaction(self, fn):
        with self._lock:
            txn = _Txn(self._data)
            result = fn(txn)
            if self.crash_before_commit:
                self.crash_before_commit -= 1
                raise StorageUnavailable("aborted before commit")
            self._data.update(txn.writes)
            if self.crash_after_commit:
                self.crash_after_commit -= 1
                raise StorageUnavailable("lost response after commit")
            return result
