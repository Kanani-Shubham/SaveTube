"""Thread-safe in-memory TTL cache for fast repeated metadata, tag, transcript, and playlist lookups."""

from __future__ import annotations

import threading
import time
from collections import OrderedDict
from typing import Any


class TTLCache:
    """Bounded, thread-safe LRU+TTL in-memory cache."""

    def __init__(self, max_size: int = 200, ttl_seconds: int = 600) -> None:
        self._max_size = max_size
        self._ttl = ttl_seconds
        self._lock = threading.Lock()
        self._store: OrderedDict[str, tuple[float, Any]] = OrderedDict()

    def get(self, key: str) -> Any | None:
        now = time.monotonic()
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return None
            expires_at, value = entry
            if now > expires_at:
                self._store.pop(key, None)
                return None
            self._store.move_to_end(key)
            return value

    def set(self, key: str, value: Any) -> None:
        expires_at = time.monotonic() + self._ttl
        with self._lock:
            if key in self._store:
                self._store.move_to_end(key)
            self._store[key] = (expires_at, value)
            while len(self._store) > self._max_size:
                self._store.popitem(last=False)


# Shared 10-minute, 200-item cache instances
info_cache = TTLCache(max_size=200, ttl_seconds=600)
transcript_cache = TTLCache(max_size=200, ttl_seconds=600)
playlist_cache = TTLCache(max_size=200, ttl_seconds=600)
