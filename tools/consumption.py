"""MCP tool: get_consumption — curva de carga horaria/cuarto-horaria."""
from __future__ import annotations

from typing import Any

import structlog
from fastmcp import FastMCP

from exceptions import DatadisError
from services.energy_service import EnergyService

logger = structlog.get_logger(__name__)


def register_tools(mcp: FastMCP, energy_service: EnergyService) -> None:
    """Register the ``get_consumption`` tool on the FastMCP instance."""

    @mcp.tool()
    async def get_consumption(
        cups: str,
        distributor_code: str,
        start_date: str,
        end_date: str,
        measurement_type: int = 0,
        point_type: int = 5,
        authorized_nif: str | None = None,
    ) -> dict[str, Any]:
        """Get hourly or quarter-hourly consumption data for a supply point.

        Returns a time-series of kWh readings. For self-consumption
        installations (CAU), generation and surplus fields are also included.

        Args:
            cups: CUPS identifier.
            distributor_code: Distributor code. Get from ``get_supplies``.
            start_date: Start month in ``YYYY/MM`` format (e.g. ``"2024/01"``).
            end_date: End month in ``YYYY/MM`` format (e.g. ``"2024/12"``).
            measurement_type: Resolution — ``0`` for hourly (default),
                              ``1`` for quarter-hourly.
            point_type: Supply point type ``1``–``5`` (default ``5``).
                        Get from ``get_supplies`` → ``point_type``.
            authorized_nif: Optional NIF for third-party queries.
        """
        log = logger.bind(tool="get_consumption", cups=cups)
        try:
            result = await energy_service.get_consumption(
                cups=cups,
                distributor_code=distributor_code,
                start_date=start_date,
                end_date=end_date,
                measurement_type=measurement_type,
                point_type=point_type,
                authorized_nif=authorized_nif,
            )
            log.info("tool_success", records=result.record_count, total_kwh=result.total_kwh)
            return {
                "success": True,
                "total_kwh": round(result.total_kwh, 3),
                "record_count": result.record_count,
                "time_curve": [r.model_dump(by_alias=False) for r in result.time_curve],
                "distributor_errors": result.distributor_errors,
            }
        except DatadisError as exc:
            log.warning("tool_error", error=exc.message)
            return {"success": False, **exc.to_dict()}
