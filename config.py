"""Configuration management for Datadis MCP Server.

All settings are read from environment variables (or .env file).
Sensitive fields use SecretStr — they are never included in repr() or logs.
"""
from __future__ import annotations

from enum import StrEnum
from functools import lru_cache

from pydantic import AnyHttpUrl, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class LogLevel(StrEnum):
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file.

    Precedence (highest to lowest):
        1. Environment variables
        2. .env file
        3. Field defaults
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Authentication ────────────────────────────────────────────────────────
    datadis_username: str = Field(
        ...,
        description="Datadis NIF/username. Sourced from DATADIS_USERNAME env var.",
    )
    datadis_password: SecretStr = Field(
        ...,
        description="Datadis password. Sourced from DATADIS_PASSWORD env var. Never logged.",
    )
    datadis_base_url: AnyHttpUrl = Field(
        default="https://datadis.es",  # type: ignore[assignment]
        description="Datadis API base URL.",
    )
    # Optional: query on behalf of a third party
    datadis_authorized_nif: str | None = Field(
        default=None,
        description="NIF of a third-party account to query on their behalf.",
    )

    # ── HTTP Client ───────────────────────────────────────────────────────────
    http_timeout: float = Field(
        default=30.0,
        ge=1.0,
        le=120.0,
        description="HTTP request timeout in seconds.",
    )
    http_max_retries: int = Field(
        default=3,
        ge=0,
        le=10,
        description="Maximum retry attempts for transient errors.",
    )
    http_retry_backoff: float = Field(
        default=1.0,
        ge=0.1,
        description="Base backoff multiplier (seconds) for exponential retry waits.",
    )
    http_ssl_verify: bool = Field(
        default=True,
        description=(
            "Verify SSL certificates. Set to False in corporate networks with "
            "SSL inspection proxies. Never disable in production."
        ),
    )

    # ── Cache ─────────────────────────────────────────────────────────────────
    cache_enabled: bool = Field(
        default=True,
        description="Enable in-memory TTL cache.",
    )
    cache_max_size: int = Field(
        default=1024,
        ge=64,
        description="Maximum total entries across all cache namespaces.",
    )
    cache_supplies_ttl: int = Field(default=86_400, ge=0, description="Supplies TTL (seconds).")
    cache_contracts_ttl: int = Field(default=86_400, ge=0, description="Contracts TTL (seconds).")
    cache_consumption_ttl: int = Field(default=3_600, ge=0, description="Consumption TTL (seconds).")
    cache_max_power_ttl: int = Field(default=3_600, ge=0, description="Max power TTL (seconds).")
    cache_reactive_ttl: int = Field(default=3_600, ge=0, description="Reactive energy TTL (seconds).")
    cache_distributors_ttl: int = Field(
        default=86_400, ge=0, description="Distributors TTL (seconds)."
    )
    cache_groups_ttl: int = Field(default=86_400, ge=0, description="Groups TTL (seconds).")

    # ── Server ────────────────────────────────────────────────────────────────
    mcp_server_name: str = Field(default="datadis-mcp")
    mcp_server_version: str = Field(default="0.1.0")
    log_level: LogLevel = Field(default=LogLevel.INFO)

    @property
    def base_url_str(self) -> str:
        """Return the base URL as a plain string without trailing slash."""
        return str(self.datadis_base_url).rstrip("/")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the application settings singleton.

    The result is cached after the first call. In tests, call
    ``get_settings.cache_clear()`` before overriding settings.
    """
    return Settings()  # type: ignore[call-arg]  # args come from env vars via pydantic-settings
