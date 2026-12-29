"""In-memory storage fake: reads, writes, atomic transactions (no network)."""
import threading
from contextlib import contextmanager


class InMemoryStore:
    """Serializable transactions via one lock. Writes are staged and applied
    atomically on clean exit; an exception inside the block discards them."""

    def __init__(self, initial=None):
        self._data = dict(initial or {})
        self._lock = threading.Lock()

    def read(self, key, default=None):
        with self._lock:
            return self._data.get(key, default)

    def _before_commit(self):  # hook for fault injection in tests
        pass

    def _after_commit(self):  # hook for fault injection in tests
        pass

    @contextmanager
    def transaction(self):
        with self._lock:
            txn = _Txn(self._data)
            yield txn
            self._before_commit()
            self._data.update(txn.staged)
        self._after_commit()  # runs after commit, lock released


class _Txn:
    def __init__(self, data):
        self._data = data
        self.staged = {}

    def get(self, key, default=None):
        return self.staged.get(key, self._data.get(key, default))

    def put(self, key, value):
        self.staged[key] = value
