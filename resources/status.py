"""MCP resource: datadis://status — estado del servidor."""
from __future__ import annotations

import json
from typing import Any

import structlog
from fastmcp import FastMCP

from auth import AuthManager
from cache import CacheManager

logger = structlog.get_logger(__name__)


def register_resources(
    mcp: FastMCP,
    cache_manager: CacheManager,
    auth_manager: AuthManager,
) -> None:
    """Register the ``datadis://status`` resource."""

    @mcp.resource("datadis://status")
    async def status_resource() -> str:
        """Current status of the Datadis MCP server.

        Returns a JSON object with:
        - ``authenticated``: whether the bearer token is currently valid.
        - ``cache_enabled``: whether in-memory TTL cache is active.
        - ``cache_stats``: per-namespace entry counts and max sizes.
        - ``version``: server version string.
        """
        payload: dict[str, Any] = {
            "authenticated": auth_manager.is_authenticated,
            "cache_enabled": cache_manager.is_enabled,
            "cache_stats": cache_manager.stats(),
            "version": "0.1.0",
        }
        logger.debug("resource_read", resource="datadis://status")
        return json.dumps(payload, indent=2)
