"""Datadis MCP Server — entry point.

- FastMCP instance configured.
- Lifespan: DatadisClient, CacheManager, EnergyService, AnalysisService
initialised on startup, closed on shutdown.
- All tools, resources, and prompts registered during startup.

Transport selection (via MCP_TRANSPORT env var):
  stdio           → for Claude Desktop, Cursor, VS Code (default)
  sse             → for HTTP-based clients (Docker, web)
  streamable-http → for streaming HTTP clients
"""
from __future__ import annotations

import os

import structlog
from fastmcp import FastMCP

from auth import AuthManager
from cache import CacheManager
from config import get_settings
from datadis_client import DatadisClient
from services.analysis_service import AnalysisService
from services.energy_service import EnergyService
from utils.logging_config import setup_logging

# ── Bootstrap logging before any other module emits logs ─────────────────────
_settings = get_settings()
setup_logging(
    log_level=str(_settings.log_level),
    json_logs=os.getenv("MCP_TRANSPORT", "stdio") != "stdio",
)

logger = structlog.get_logger(__name__)

# ── Application singletons — created once during lifespan ─────────────────────
_auth_manager: AuthManager | None = None
_datadis_client: DatadisClient | None = None
_cache_manager: CacheManager | None = None
_energy_service: EnergyService | None = None
_analysis_service: AnalysisService | None = None

def get_auth_manager() -> AuthManager:
    """Return the application-scoped AuthManager (available after startup)."""
    if _auth_manager is None:
        raise RuntimeError("AuthManager not initialised — server not started")
    return _auth_manager


def get_datadis_client() -> DatadisClient:
    """Return the application-scoped DatadisClient (available after startup)."""
    if _datadis_client is None:
        raise RuntimeError("DatadisClient not initialised — server not started")
    return _datadis_client


def get_cache_manager() -> CacheManager:
    """Return the application-scoped CacheManager (available after startup)."""
    if _cache_manager is None:
        raise RuntimeError("CacheManager not initialised — server not started")
    return _cache_manager


def get_energy_service() -> EnergyService:
    """Return the application-scoped EnergyService (available after startup)."""
    if _energy_service is None:
        raise RuntimeError("EnergyService not initialised — server not started")
    return _energy_service


def get_analysis_service() -> AnalysisService:
    """Return the application-scoped AnalysisService (available after startup)."""
    if _analysis_service is None:
        raise RuntimeError("AnalysisService not initialised — server not started")
    return _analysis_service


# ── FastMCP server ────────────────────────────────────────────────────────────
mcp: FastMCP = FastMCP(
    name=_settings.mcp_server_name,
    # version is set via mcp_server_version in settings
)

# ── Lifespan (startup / shutdown hooks) ───────────────────────────────────────

async def _startup() -> None:
    global _auth_manager, _datadis_client, _cache_manager
    global _energy_service, _analysis_service

    logger.info(
        "server_starting",
        name=_settings.mcp_server_name,
        version=_settings.mcp_server_version,
        base_url=_settings.base_url_str,
    )

    _auth_manager = AuthManager(_settings)
    _cache_manager = CacheManager(_settings)

    # Open the shared httpx.AsyncClient connection pool
    _datadis_client = DatadisClient(_settings, _auth_manager)
    await _datadis_client.__aenter__()

    # Build service layer
    _energy_service = EnergyService(_datadis_client, _cache_manager)
    _analysis_service = AnalysisService(_energy_service)

    # Register tools, resources, and prompts
    from prompts import register_all_prompts
    from resources import register_all_resources
    from tools import register_all_tools

    register_all_tools(mcp, _energy_service, _analysis_service)
    register_all_resources(mcp, _energy_service, _cache_manager, _auth_manager)
    register_all_prompts(mcp)

    logger.info(
        "server_started",
        cache_enabled=_cache_manager.is_enabled,
        cache_stats=_cache_manager.stats(),
    )


async def _shutdown() -> None:
    global _datadis_client

    logger.info("server_shutting_down")

    if _datadis_client is not None:
        await _datadis_client.__aexit__(None, None, None)
        _datadis_client = None

    logger.info("server_stopped")



# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import asyncio

    transport = os.getenv("MCP_TRANSPORT", "stdio")
    host = os.getenv("MCP_HOST", "0.0.0.0")
    port = int(os.getenv("MCP_PORT", "8000"))

    logger.info("launching", transport=transport)

    # Run startup hook manually before handing off to FastMCP
    asyncio.run(_startup())

    try:
        if transport == "stdio":
            mcp.run(transport="stdio")
        elif transport == "sse":
            mcp.run(transport="sse", host=host, port=port)
        else:
            mcp.run(transport="streamable-http", host=host, port=port)
    finally:
        asyncio.run(_shutdown())
