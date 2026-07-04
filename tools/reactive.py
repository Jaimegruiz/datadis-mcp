"""MCP tool: get_reactive_energy — energía reactiva por periodos de facturación."""
from __future__ import annotations

from typing import Any

import structlog
from fastmcp import FastMCP

from exceptions import DatadisError
from services.energy_service import EnergyService

logger = structlog.get_logger(__name__)


def register_tools(mcp: FastMCP, energy_service: EnergyService) -> None:
    """Register the ``get_reactive_energy`` tool on the FastMCP instance."""

    @mcp.tool()
    async def get_reactive_energy(
        cups: str,
        distributor_code: str,
        start_date: str,
        end_date: str,
        authorized_nif: str | None = None,
    ) -> dict[str, Any]:
        """Get reactive energy data for a supply point broken down by period (P1–P6).

        Reactive energy (kVARh) indicates the efficiency of electrical equipment.
        High reactive energy may result in power factor penalties on the bill.

        Args:
            cups: CUPS identifier.
            distributor_code: Distributor code. Get from ``get_supplies``.
            start_date: Start month in ``YYYY/MM`` format (e.g. ``"2024/01"``).
            end_date: End month in ``YYYY/MM`` format (e.g. ``"2024/12"``).
            authorized_nif: Optional NIF for third-party queries.
        """
        log = logger.bind(tool="get_reactive_energy", cups=cups)
        try:
            result = await energy_service.get_reactive_energy(
                cups=cups,
                distributor_code=distributor_code,
                start_date=start_date,
                end_date=end_date,
                authorized_nif=authorized_nif,
            )
            re = result.reactive_energy
            log.info("tool_success", has_data=re is not None)
            return {
                "success": True,
                "reactive_energy": re.model_dump(by_alias=False) if re else None,
                "total_kvarh": re.total_kwh if re else None,
                "distributor_errors": result.distributor_errors,
            }
        except DatadisError as exc:
            log.warning("tool_error", error=exc.message)
            return {"success": False, **exc.to_dict()}
