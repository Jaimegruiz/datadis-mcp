"""Tests for config.py — Settings loading and validation."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from config import LogLevel, Settings, get_settings


class TestSettings:
    def test_loads_from_env_vars(self, test_settings: Settings) -> None:
        assert test_settings.datadis_username == "test_user_12345678A"

    def test_password_is_secret(self, test_settings: Settings) -> None:
        # SecretStr must not expose the value via repr or str
        assert "test_password_secure" not in repr(test_settings.datadis_password)
        assert "test_password_secure" not in str(test_settings.datadis_password)

    def test_password_accessible_via_get_secret_value(self, test_settings: Settings) -> None:
        assert test_settings.datadis_password.get_secret_value() == "test_password_secure"

    def test_base_url_str_strips_trailing_slash(self) -> None:
        s = Settings(
            datadis_username="u",
            datadis_password="p",  # type: ignore[arg-type]
            datadis_base_url="https://datadis.es/",  # type: ignore[arg-type]
        )
        assert not s.base_url_str.endswith("/")

    def test_default_values(self, test_settings: Settings) -> None:
        assert test_settings.http_timeout == 5.0  # overridden in fixture
        assert test_settings.cache_enabled is False
        assert test_settings.log_level == LogLevel.INFO

    def test_cache_ttls_are_positive(self, test_settings: Settings) -> None:
        for attr in (
            "cache_supplies_ttl",
            "cache_contracts_ttl",
            "cache_consumption_ttl",
            "cache_max_power_ttl",
            "cache_reactive_ttl",
            "cache_distributors_ttl",
        ):
            assert getattr(test_settings, attr) >= 0

    def test_missing_username_raises(self) -> None:
        # Empty string is technically valid for str fields; test missing key instead
        with pytest.raises((ValidationError, ValueError)):
            Settings(
                datadis_username=None,  # type: ignore[arg-type]
                datadis_password="pw",  # type: ignore[arg-type]
            )

    def test_singleton_via_get_settings(self, test_settings: Settings) -> None:
        # get_settings() uses lru_cache — must return the same object
        s1 = get_settings()
        s2 = get_settings()
        assert s1 is s2

    def test_log_level_enum(self, test_settings: Settings) -> None:
        assert test_settings.log_level in LogLevel
