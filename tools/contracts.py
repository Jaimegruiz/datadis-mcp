"""MCP tool: get_contract — detalle del contrato de un CUPS."""
from __future__ import annotations

from typing import Any

import structlog
from fastmcp import FastMCP

from exceptions import DatadisError
from services.energy_service import EnergyService

logger = structlog.get_logger(__name__)


def register_tools(mcp: FastMCP, energy_service: EnergyService) -> None:
    """Register the ``get_contract`` tool on the FastMCP instance."""

    @mcp.tool()
    async def get_contract(
        cups: str,
        distributor_code: str,
        authorized_nif: str | None = None,
    ) -> dict[str, Any]:
        """Get contract details for a specific supply point (CUPS).

        Returns tariff type, contracted power per period, marketer, and
        self-consumption info (CAU, installed capacity) if applicable.

        Args:
            cups: CUPS identifier (e.g. ``ES0021000123456789AB``).
            distributor_code: Distributor code (e.g. ``"0023"``). Obtain this
                              from ``get_supplies`` → ``distributor_code``.
            authorized_nif: Optional NIF for third-party queries.
        """
        log = logger.bind(tool="get_contract", cups=cups)
        try:
            result = await energy_service.get_contract(
                cups=cups,
                distributor_code=distributor_code,
                authorized_nif=authorized_nif,
            )
            log.info("tool_success", contracts=len(result.contract))
            return {
                "success": True,
                "contracts": [c.model_dump(by_alias=False) for c in result.contract],
                "distributor_errors": result.distributor_errors,
            }
        except DatadisError as exc:
            log.warning("tool_error", error=exc.message)
            return {"success": False, **exc.to_dict()}
