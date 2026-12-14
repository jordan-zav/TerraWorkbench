"""Thread-safe LRU with a budget for retained NumPy buffers."""

from collections import OrderedDict
from collections.abc import Hashable
from threading import RLock
from typing import Any

import numpy as np


def _buffers(value: Any) -> tuple[dict[int, int], list[np.ndarray]]:
    sizes: dict[int, int] = {}
    arrays: list[np.ndarray] = []
    seen: set[int] = set()
    pending = [value]
    while pending:
        item = pending.pop()
        identity = id(item)
        if identity in seen:
            continue
        seen.add(identity)
        if isinstance(item, np.ndarray):
            arrays.append(item)
            owner = item
            while isinstance(owner.base, np.ndarray):
                owner = owner.base
                arrays.append(owner)
            sizes[id(owner)] = owner.nbytes
        elif isinstance(item, dict):
            pending.extend(item.values())
        elif isinstance(item, tuple):
            pending.extend(item)
    return sizes, arrays


class ByteBudgetLRU:
    """Count array storage once across entries sharing a NumPy base.

    Values and their containers must retain their structure while cached.
    Existing writable aliases remain the responsibility of the caller.
    """

    def __init__(self, max_bytes: int = 256 * 1024 * 1024) -> None:
        if max_bytes < 0:
            raise ValueError("max_bytes must be nonnegative")
        self._max_bytes = max_bytes
        self._used_bytes = 0
        self._entries: OrderedDict[Hashable, tuple[Any, dict[int, int]]] = OrderedDict()
        self._refs: dict[int, int] = {}
        self._lock = RLock()
        self._hits = self._misses = self._evictions = 0

    @property
    def max_bytes(self) -> int:
        return self._max_bytes

    @property
    def used_bytes(self) -> int:
        with self._lock:
            return self._used_bytes

    def get(self, key: Hashable, default: Any = None) -> Any:
        with self._lock:
            if key in self._entries:
                self._hits += 1
                self._entries.move_to_end(key)
                return self._entries[key][0]
            self._misses += 1
            return default

    def _drop(self, key: Hashable) -> None:
        _, sizes = self._entries.pop(key)
        for owner, size in sizes.items():
            self._refs[owner] -= 1
            if self._refs[owner] == 0:
                del self._refs[owner]
                self._used_bytes -= size

    def put(self, key: Hashable, value: Any) -> bool:
        with self._lock:
            sizes, arrays = _buffers(value)
            if key in self._entries:
                self._drop(key)
            if sum(sizes.values()) > self._max_bytes:
                return False
            for array in arrays:
                array.flags.writeable = False
            for owner, size in sizes.items():
                if owner not in self._refs:
                    self._used_bytes += size
                self._refs[owner] = self._refs.get(owner, 0) + 1
            self._entries[key] = value, sizes
            while self._used_bytes > self._max_bytes:
                self._drop(next(iter(self._entries)))
                self._evictions += 1
            return True

    def invalidate_prefix(self, prefix: str | tuple) -> int:
        with self._lock:
            keys = [
                key for key in self._entries
                if (isinstance(prefix, str) and isinstance(key, str)
                    and key.startswith(prefix))
                or (isinstance(prefix, tuple) and isinstance(key, tuple)
                    and key[:len(prefix)] == prefix)
            ]
            for key in keys:
                self._drop(key)
            return len(keys)

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()
            self._refs.clear()
            self._used_bytes = 0

    def stats(self) -> dict[str, int]:
        with self._lock:
            return {
                "entries": len(self._entries),
                "used_bytes": self._used_bytes,
                "max_bytes": self._max_bytes,
                "hits": self._hits,
                "misses": self._misses,
                "evictions": self._evictions,
            }
