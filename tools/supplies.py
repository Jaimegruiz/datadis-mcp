"""MCP tool: get_supplies — lista puntos de suministro (CUPS)."""
from __future__ import annotations

from typing import Any

import structlog
from fastmcp import FastMCP

from exceptions import DatadisError
from services.energy_service import EnergyService

logger = structlog.get_logger(__name__)


def register_tools(mcp: FastMCP, energy_service: EnergyService) -> None:
    """Register the ``get_supplies`` tool on the FastMCP instance."""

    @mcp.tool()
    async def get_supplies(
        authorized_nif: str | None = None,
    ) -> dict[str, Any]:
        """Get all electricity supply points (CUPS) for the authenticated account.

        Returns a list of supply points with address, distributor, province, and
        validity dates. Use this tool first to discover available CUPS before
        querying consumption data, contracts, or max power.

        Args:
            authorized_nif: NIF of a third-party account to query on their behalf.
                            Omit to query your own account.
        """
        log = logger.bind(tool="get_supplies")
        try:
            result = await energy_service.get_supplies(authorized_nif=authorized_nif)
            log.info("tool_success", count=len(result.supplies))
            return {
                "success": True,
                "count": len(result.supplies),
                "supplies": [s.model_dump(by_alias=False) for s in result.supplies],
                "distributor_errors": result.distributor_errors,
            }
        except DatadisError as exc:
            log.warning("tool_error", error=exc.message)
            return {"success": False, **exc.to_dict()}
