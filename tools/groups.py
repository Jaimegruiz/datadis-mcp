"""MCP tool: get_groups — grupos de suministro del usuario."""
from __future__ import annotations

from typing import Any

import structlog
from fastmcp import FastMCP

from exceptions import DatadisError
from services.energy_service import EnergyService

logger = structlog.get_logger(__name__)


def register_tools(mcp: FastMCP, energy_service: EnergyService) -> None:
    """Register the ``get_groups`` tool on the FastMCP instance."""

    @mcp.tool()
    async def get_groups() -> dict[str, Any]:
        """Get the supply groups defined for the authenticated account.

        Groups allow organising multiple supply points under a named category
        (e.g. by building, location, or business unit).

        Returns a list of group names and descriptions.
        """
        log = logger.bind(tool="get_groups")
        try:
            result = await energy_service.get_groups()
            log.info("tool_success", count=len(result))
            return {
                "success": True,
                "count": len(result),
                "groups": [g.model_dump(by_alias=False) for g in result],
            }
        except DatadisError as exc:
            log.warning("tool_error", error=exc.message)
            return {"success": False, **exc.to_dict()}
