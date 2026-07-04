"""MCP tool: get_max_power — potencia máxima registrada por periodo de facturación."""
from __future__ import annotations

from typing import Any

import structlog
from fastmcp import FastMCP

from exceptions import DatadisError
from services.energy_service import EnergyService

logger = structlog.get_logger(__name__)


def register_tools(mcp: FastMCP, energy_service: EnergyService) -> None:
    """Register the ``get_max_power`` tool on the FastMCP instance."""

    @mcp.tool()
    async def get_max_power(
        cups: str,
        distributor_code: str,
        start_date: str,
        end_date: str,
        authorized_nif: str | None = None,
    ) -> dict[str, Any]:
        """Get maximum power demand readings for a supply point.

        Returns the recorded maximum power (kW) per billing period.
        Useful for verifying that contracted power matches actual demand.

        Args:
            cups: CUPS identifier.
            distributor_code: Distributor code. Get from ``get_supplies``.
            start_date: Start month in ``YYYY/MM`` format (e.g. ``"2024/01"``).
            end_date: End month in ``YYYY/MM`` format (e.g. ``"2024/12"``).
            authorized_nif: Optional NIF for third-party queries.
        """
        log = logger.bind(tool="get_max_power", cups=cups)
        try:
            result = await energy_service.get_max_power(
                cups=cups,
                distributor_code=distributor_code,
                start_date=start_date,
                end_date=end_date,
                authorized_nif=authorized_nif,
            )
            log.info("tool_success", records=len(result.max_power), peak=result.peak_power)
            return {
                "success": True,
                "peak_power_kw": result.peak_power,
                "record_count": len(result.max_power),
                "max_power": [r.model_dump(by_alias=False) for r in result.max_power],
                "distributor_errors": result.distributor_errors,
            }
        except DatadisError as exc:
            log.warning("tool_error", error=exc.message)
            return {"success": False, **exc.to_dict()}
