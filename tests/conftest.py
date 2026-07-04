"""Shared pytest fixtures for the Datadis MCP test suite."""
from __future__ import annotations

import os

import pytest

# ── Set required env vars before pydantic-settings loads ─────────────────────
# These are applied at import time so Settings() can be instantiated without a
# real .env file during test runs.
os.environ.setdefault("DATADIS_USERNAME", "test_user_12345678A")
os.environ.setdefault("DATADIS_PASSWORD", "test_password_secure")
os.environ.setdefault("DATADIS_BASE_URL", "https://test.datadis.es")
os.environ.setdefault("CACHE_ENABLED", "false")  # disable cache in tests by default

from auth import AuthManager
from cache import CacheManager
from config import Settings, get_settings


@pytest.fixture(autouse=True)
def clear_settings_cache() -> None:
    """Clear the lru_cache on get_settings() before each test.

    This ensures that env var overrides in individual tests take effect.
    """
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def test_settings() -> Settings:
    """Return a Settings instance pre-configured for testing.

    Cache is disabled to avoid cross-test state pollution.
    """
    return Settings(
        datadis_username="test_user_12345678A",
        datadis_password="test_password_secure",  # type: ignore[arg-type]
        datadis_base_url="https://test.datadis.es",  # type: ignore[arg-type]
        cache_enabled=False,
        http_max_retries=1,   # fail fast in tests
        http_timeout=5.0,
    )


@pytest.fixture
def auth_manager(test_settings: Settings) -> AuthManager:
    """Return an unauthenticated AuthManager using test settings."""
    return AuthManager(test_settings)


@pytest.fixture
def cache_manager(test_settings: Settings) -> CacheManager:
    """Return a CacheManager (disabled) using test settings."""
    return CacheManager(test_settings)
