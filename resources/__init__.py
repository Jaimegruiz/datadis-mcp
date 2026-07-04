"""Resources package — MCP resource registration."""
from __future__ import annotations

from fastmcp import FastMCP

from auth import AuthManager
from cache import CacheManager
from services.energy_service import EnergyService


def register_all_resources(
    mcp: FastMCP,
    energy_service: EnergyService,
    cache_manager: CacheManager,
    auth_manager: AuthManager,
) -> None:
    """Register every MCP resource on the given FastMCP instance."""
    from resources import distributors, groups, status

    status.register_resources(mcp, cache_manager, auth_manager)
    distributors.register_resources(mcp, energy_service)
    groups.register_resources(mcp, energy_service)


__all__ = ["register_all_resources"]
