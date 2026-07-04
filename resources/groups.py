"""MCP resource: datadis://groups — grupos de suministro del usuario."""
from __future__ import annotations

import json

import structlog
from fastmcp import FastMCP

from exceptions import DatadisError
from services.energy_service import EnergyService

logger = structlog.get_logger(__name__)


def register_resources(mcp: FastMCP, energy_service: EnergyService) -> None:
    """Register the ``datadis://groups`` resource."""

    @mcp.resource("datadis://groups")
    async def groups_resource() -> str:
        """Supply groups defined for the authenticated account.

        Returns a JSON list of group names and descriptions.
        Results are cached for 24h.
        """
        logger.debug("resource_read", resource="datadis://groups")
        try:
            result = await energy_service.get_groups()
            return json.dumps(
                {
                    "groups": [g.model_dump(by_alias=False) for g in result],
                    "count": len(result),
                },
                indent=2,
            )
        except DatadisError as exc:
            return json.dumps({"error": exc.message, "error_code": str(exc.status_code)})
