"""MCP resource: datadis://distributors — catálogo de distribuidoras."""
from __future__ import annotations

import json

import structlog
from fastmcp import FastMCP

from exceptions import DatadisError
from services.energy_service import EnergyService

logger = structlog.get_logger(__name__)


def register_resources(mcp: FastMCP, energy_service: EnergyService) -> None:
    """Register the ``datadis://distributors`` resource."""

    @mcp.resource("datadis://distributors")
    async def distributors_resource() -> str:
        """Catalogue of electricity distributors linked to the account.

        Returns a JSON list of distributor codes. Results are cached for 24h.
        Use these codes in ``distributor_code`` parameters of other tools.
        """
        logger.debug("resource_read", resource="datadis://distributors")
        try:
            result = await energy_service.get_distributors()
            return json.dumps(
                {
                    "distributor_codes": result.codes,
                    "count": len(result.codes),
                },
                indent=2,
            )
        except DatadisError as exc:
            return json.dumps({"error": exc.message, "error_code": str(exc.status_code)})
