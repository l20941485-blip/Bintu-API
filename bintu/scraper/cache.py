"""In-memory TTL cache for scraped HTML content."""

import threading
import time
from collections import OrderedDict
from collections.abc import Callable
from typing import Any, Generic, TypeVar

# Entry count alone does not bound memory: an entry can be as large as the
# scraper's body limit (MAX_HTML_BYTES). Callers that can measure entries pass
# max_bytes and size_of so total memory stays bounded whatever that limit is.
DEFAULT_MAX_ENTRIES = 64
DEFAULT_MAX_BYTES = 64 * 1024 * 1024
T = TypeVar("T")


class TTLCache(Generic[T]):
    """Thread-safe in-memory cache with per-entry expiration and a bounded size.

    Handlers run in Starlette's threadpool, so every access is guarded by a lock.
    Eviction is least-recently-used, and expired entries are dropped lazily on
    read, which keeps memory bounded without a background reaper. When both
    ``max_bytes`` and ``size_of`` are given, total entry size is bounded too and
    an entry larger than ``max_bytes`` is not cached.
    """

    def __init__(
        self,
        ttl_seconds: int,
        max_entries: int = DEFAULT_MAX_ENTRIES,
        max_bytes: int | None = None,
        size_of: Callable[[T], int] | None = None,
    ) -> None:
        self._ttl = max(ttl_seconds, 0)
        self._max_entries = max(max_entries, 1)
        self._size_of = size_of
        self._max_bytes = max(max_bytes, 1) if (max_bytes is not None and size_of) else None
        self._store: OrderedDict[str, tuple[T, float]] = OrderedDict()
        self._sizes: dict[str, int] = {}
        self._total_bytes = 0
        self._lock = threading.Lock()

    def _remove(self, key: str) -> None:
        if self._store.pop(key, None) is not None:
            self._total_bytes -= self._sizes.pop(key, 0)

    def get(self, key: str) -> T | None:
        """Return cached value if present and not expired, else None."""
        now = time.monotonic()
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return None
            value, expires_at = entry
            if now >= expires_at:
                self._remove(key)
                return None
            self._store.move_to_end(key)
            return value

    def set(self, key: str, value: T) -> None:
        """Store value with expiration time based on TTL, evicting oldest entries."""
        size = self._size_of(value) if self._size_of else 0
        with self._lock:
            self._remove(key)
            if self._max_bytes is not None and size > self._max_bytes:
                return
            self._store[key] = (value, time.monotonic() + self._ttl)
            self._sizes[key] = size
            self._total_bytes += size
            while len(self._store) > self._max_entries or (
                self._max_bytes is not None and self._total_bytes > self._max_bytes
            ):
                self._remove(next(iter(self._store)))

    def clear(self) -> None:
        """Remove all cached entries."""
        with self._lock:
            self._store.clear()
            self._sizes.clear()
            self._total_bytes = 0

    def __len__(self) -> int:
        with self._lock:
            return len(self._store)


def html_entry_size(entry: object) -> int:
    """Return the body size in bytes of a cached document or its wrapper entry."""
    doc = getattr(entry, "document", entry)
    return len(getattr(doc, "body", b"") or b"")


def build_html_cache(ttl_seconds: int, max_body_bytes: int) -> "TTLCache[Any]":
    """Build the fetched-HTML cache with a byte budget.

    The budget is never smaller than the largest page the fetcher accepts, so
    any allowed page can be cached.
    """
    budget = max(DEFAULT_MAX_BYTES, max_body_bytes)
    return TTLCache(ttl_seconds, max_bytes=budget, size_of=html_entry_size)
