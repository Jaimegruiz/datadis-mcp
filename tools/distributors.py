"""MCP tool: get_distributors — distribuidoras con suministros activos."""
from __future__ import annotations

from typing import Any

import structlog
from fastmcp import FastMCP

from exceptions import DatadisError
from services.energy_service import EnergyService

logger = structlog.get_logger(__name__)


def register_tools(mcp: FastMCP, energy_service: EnergyService) -> None:
    """Register the ``get_distributors`` tool on the FastMCP instance."""

    @mcp.tool()
    async def get_distributors(
        authorized_nif: str | None = None,
    ) -> dict[str, Any]:
        """Get the list of electricity distributors associated with the account.

        Returns distributor codes that have at least one active supply point.
        Use this to understand which distributors manage the account's supplies.

        Args:
            authorized_nif: Optional NIF for third-party queries.
        """
        log = logger.bind(tool="get_distributors")
        try:
            result = await energy_service.get_distributors(authorized_nif=authorized_nif)
            log.info("tool_success", count=len(result.codes))
            return {
                "success": True,
                "distributor_codes": result.codes,
                "count": len(result.codes),
                "distributor_errors": result.distributor_errors,
            }
        except DatadisError as exc:
            log.warning("tool_error", error=exc.message)
            return {"success": False, **exc.to_dict()}
