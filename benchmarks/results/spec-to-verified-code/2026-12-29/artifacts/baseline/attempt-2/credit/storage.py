"""Storage interface and an in-memory implementation (test double)."""
import copy
import threading
from typing import Any, Callable, Optional, Protocol


class Tx(Protocol):
    def get(self, key: str) -> Optional[dict]: ...
    def put(self, key: str, value: dict) -> None: ...
    def put_if_absent(self, key: str, value: dict) -> bool: ...


class Storage(Protocol):
    def get(self, key: str) -> Optional[dict]: ...
    def transaction(self, fn: Callable[[Tx], Any]) -> Any:
        """Run fn atomically (all writes commit or none). Serializable with
        respect to other transactions. If fn raises, nothing is written."""


class _Tx:
    def __init__(self, data):
        self.data = data

    def get(self, key):
        v = self.data.get(key)
        return copy.deepcopy(v)

    def put(self, key, value):
        self.data[key] = copy.deepcopy(value)

    def put_if_absent(self, key, value):
        if key in self.data:
            return False
        self.put(key, value)
        return True


class InMemoryStore:
    def __init__(self):
        self._data = {}
        self._lock = threading.Lock()

    def get(self, key):
        with self._lock:
            return copy.deepcopy(self._data.get(key))

    def transaction(self, fn):
        with self._lock:
            staged = copy.deepcopy(self._data)
            result = fn(_Tx(staged))
            self._data = staged  # commit only if fn did not raise
            return result
