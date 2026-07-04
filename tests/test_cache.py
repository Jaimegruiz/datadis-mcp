"""Tests for cache/cache_manager.py."""
from __future__ import annotations

import pytest

from cache import NS_CONSUMPTION, NS_SUPPLIES, CacheManager
from config import Settings


@pytest.fixture
def enabled_settings(test_settings: Settings) -> Settings:
    """Return settings with cache enabled for cache-specific tests."""
    return Settings(
        datadis_username=test_settings.datadis_username,
        datadis_password="test_password_secure",  # type: ignore[arg-type]
        datadis_base_url=str(test_settings.datadis_base_url),  # type: ignore[arg-type]
        cache_enabled=True,
        cache_max_size=100,
        cache_supplies_ttl=3600,
        cache_consumption_ttl=300,
    )


@pytest.fixture
def enabled_cache(enabled_settings: Settings) -> CacheManager:
    return CacheManager(enabled_settings)


class TestCacheManagerDisabled:
    async def test_get_returns_none_when_disabled(
        self, cache_manager: CacheManager
    ) -> None:
        assert cache_manager.is_enabled is False
        result = await cache_manager.get(NS_SUPPLIES, nif="test")
        assert result is None

    async def test_set_is_no_op_when_disabled(
        self, cache_manager: CacheManager
    ) -> None:
        await cache_manager.set(NS_SUPPLIES, {"data": "value"}, nif="test")
        result = await cache_manager.get(NS_SUPPLIES, nif="test")
        assert result is None


class TestCacheManagerEnabled:
    async def test_set_and_get_same_value(self, enabled_cache: CacheManager) -> None:
        value = {"supplies": ["ES001"]}
        await enabled_cache.set(NS_SUPPLIES, value, nif="user1")
        result = await enabled_cache.get(NS_SUPPLIES, nif="user1")
        assert result == value

    async def test_different_kwargs_produce_different_keys(
        self, enabled_cache: CacheManager
    ) -> None:
        await enabled_cache.set(NS_SUPPLIES, "value_a", nif="user1")
        await enabled_cache.set(NS_SUPPLIES, "value_b", nif="user2")
        assert await enabled_cache.get(NS_SUPPLIES, nif="user1") == "value_a"
        assert await enabled_cache.get(NS_SUPPLIES, nif="user2") == "value_b"

    async def test_miss_returns_none(self, enabled_cache: CacheManager) -> None:
        result = await enabled_cache.get(NS_SUPPLIES, nif="nonexistent")
        assert result is None

    async def test_invalidate_removes_entry(self, enabled_cache: CacheManager) -> None:
        await enabled_cache.set(NS_SUPPLIES, "some_value", nif="user1")
        await enabled_cache.invalidate(NS_SUPPLIES, nif="user1")
        result = await enabled_cache.get(NS_SUPPLIES, nif="user1")
        assert result is None

    async def test_clear_namespace_removes_all(
        self, enabled_cache: CacheManager
    ) -> None:
        await enabled_cache.set(NS_SUPPLIES, "v1", nif="user1")
        await enabled_cache.set(NS_SUPPLIES, "v2", nif="user2")
        await enabled_cache.clear_namespace(NS_SUPPLIES)
        assert await enabled_cache.get(NS_SUPPLIES, nif="user1") is None
        assert await enabled_cache.get(NS_SUPPLIES, nif="user2") is None

    async def test_clear_all_removes_all_namespaces(
        self, enabled_cache: CacheManager
    ) -> None:
        await enabled_cache.set(NS_SUPPLIES, "s1", nif="u1")
        await enabled_cache.set(NS_CONSUMPTION, "c1", cups="ES001")
        await enabled_cache.clear_all()
        assert await enabled_cache.get(NS_SUPPLIES, nif="u1") is None
        assert await enabled_cache.get(NS_CONSUMPTION, cups="ES001") is None

    async def test_unknown_namespace_returns_none(
        self, enabled_cache: CacheManager
    ) -> None:
        result = await enabled_cache.get("nonexistent_namespace", key="v")
        assert result is None

    async def test_stats_returns_per_namespace_info(
        self, enabled_cache: CacheManager
    ) -> None:
        stats = enabled_cache.stats()
        assert NS_SUPPLIES in stats
        assert NS_CONSUMPTION in stats
        assert "size" in stats[NS_SUPPLIES]
        assert "max_size" in stats[NS_SUPPLIES]

    async def test_is_enabled_true(self, enabled_cache: CacheManager) -> None:
        assert enabled_cache.is_enabled is True
