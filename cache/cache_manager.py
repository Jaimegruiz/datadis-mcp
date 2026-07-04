"""Per-namespace TTL cache manager.

Design decisions
----------------
* Each resource type (supplies, contracts, consumption…) gets its own
  ``cachetools.TTLCache`` instance with an independently configured TTL.
  This means a supplies entry (24h TTL) never evicts a consumption entry (1h TTL).
* Cache keys are SHA-256 hashes of the serialized kwargs dict.
  This prevents cache poisoning via crafted parameter strings and keeps
  key length bounded regardless of parameter count.
* The ``cachetools.TTLCache`` is synchronous but Python's GIL protects
  dict operations in CPython, making single-threaded access safe in async
  contexts (all operations are O(1) and complete before yielding).
* ``cache_enabled=False`` causes all methods to be no-ops, making it trivial
  to disable caching in tests without mocking.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Final

import cachetools
import structlog

from config import Settings

logger = structlog.get_logger(__name__)

# Canonical namespace names — used as keys in self._caches
NS_SUPPLIES: Final[str] = "supplies"
NS_CONTRACTS: Final[str] = "contracts"
NS_CONSUMPTION: Final[str] = "consumption"
NS_MAX_POWER: Final[str] = "max_power"
NS_REACTIVE: Final[str] = "reactive"
NS_DISTRIBUTORS: Final[str] = "distributors"
NS_GROUPS: Final[str] = "groups"

ALL_NAMESPACES: Final[tuple[str, ...]] = (
    NS_SUPPLIES,
    NS_CONTRACTS,
    NS_CONSUMPTION,
    NS_MAX_POWER,
    NS_REACTIVE,
    NS_DISTRIBUTORS,
    NS_GROUPS,
)


class CacheManager:
    """Manages multiple per-namespace TTL caches.

    Usage::

        cache = CacheManager(settings)

        # Store a value
        await cache.set(NS_SUPPLIES, supplies_response, nif="12345678A")

        # Retrieve a value (None on miss)
        cached = await cache.get(NS_SUPPLIES, nif="12345678A")

        # Invalidate one entry
        await cache.invalidate(NS_SUPPLIES, nif="12345678A")

        # Clear an entire namespace
        await cache.clear_namespace(NS_SUPPLIES)
    """

    def __init__(self, settings: Settings) -> None:
        self._enabled = settings.cache_enabled
        self._max_size = settings.cache_max_size
        self._log = logger.bind(component="cache_manager")

        # Map namespace → TTL (seconds)
        self._ttl_map: dict[str, int] = {
            NS_SUPPLIES: settings.cache_supplies_ttl,
            NS_CONTRACTS: settings.cache_contracts_ttl,
            NS_CONSUMPTION: settings.cache_consumption_ttl,
            NS_MAX_POWER: settings.cache_max_power_ttl,
            NS_REACTIVE: settings.cache_reactive_ttl,
            NS_DISTRIBUTORS: settings.cache_distributors_ttl,
            NS_GROUPS: settings.cache_groups_ttl,
        }

        # One TTLCache per namespace — only created when caching is enabled
        self._caches: dict[str, cachetools.TTLCache[str, Any]] = {}
        if self._enabled:
            for ns, ttl in self._ttl_map.items():
                self._caches[ns] = cachetools.TTLCache(
                    maxsize=self._max_size, ttl=ttl
                )

    # ── Public async interface ────────────────────────────────────────────────

    async def get(self, namespace: str, **kwargs: Any) -> Any | None:
        """Return the cached value, or ``None`` on miss / disabled cache."""
        if not self._enabled:
            return None
        cache = self._caches.get(namespace)
        if cache is None:
            self._log.warning("unknown_namespace", namespace=namespace)
            return None

        key = self._make_key(**kwargs)
        value = cache.get(key)

        if value is not None:
            self._log.debug("cache_hit", namespace=namespace)
        else:
            self._log.debug("cache_miss", namespace=namespace)

        return value

    async def set(self, namespace: str, value: Any, **kwargs: Any) -> None:
        """Store a value in the given namespace cache."""
        if not self._enabled:
            return
        cache = self._caches.get(namespace)
        if cache is None:
            self._log.warning("unknown_namespace_on_set", namespace=namespace)
            return

        key = self._make_key(**kwargs)
        cache[key] = value
        self._log.debug("cache_set", namespace=namespace)

    async def invalidate(self, namespace: str, **kwargs: Any) -> None:
        """Remove a single entry from the cache."""
        if not self._enabled:
            return
        cache = self._caches.get(namespace)
        if cache is None:
            return

        key = self._make_key(**kwargs)
        cache.pop(key, None)
        self._log.debug("cache_invalidated", namespace=namespace)

    async def clear_namespace(self, namespace: str) -> None:
        """Remove all entries in a namespace (e.g. after a detected data change)."""
        if not self._enabled:
            return
        cache = self._caches.get(namespace)
        if cache is not None:
            cache.clear()
        self._log.info("namespace_cleared", namespace=namespace)

    async def clear_all(self) -> None:
        """Remove all entries in all namespaces."""
        if not self._enabled:
            return
        for cache in self._caches.values():
            cache.clear()
        self._log.info("all_caches_cleared")

    # ── Introspection ─────────────────────────────────────────────────────────

    @property
    def is_enabled(self) -> bool:
        return self._enabled

    def stats(self) -> dict[str, dict[str, int]]:
        """Return current size and max size per namespace (for observability)."""
        return {
            ns: {
                "size": len(cache),
                "max_size": int(cache.maxsize),
                "ttl": int(self._ttl_map.get(ns, 0)),
            }
            for ns, cache in self._caches.items()
        }

    # ── Internal helpers ──────────────────────────────────────────────────────

    @staticmethod
    def _make_key(**kwargs: Any) -> str:
        """Produce a stable, bounded cache key from arbitrary keyword arguments.

        Args are JSON-serialized with sorted keys and hashed with SHA-256.
        This prevents key collisions and keeps key length bounded.
        """
        payload = json.dumps(kwargs, sort_keys=True, default=str)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()
