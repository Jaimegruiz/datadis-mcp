"""MCP tools semánticas — análisis energético de alto nivel."""
from __future__ import annotations

from typing import Any

import structlog
from fastmcp import FastMCP

from exceptions import DatadisError
from services.analysis_service import AnalysisService

logger = structlog.get_logger(__name__)


def register_tools(mcp: FastMCP, analysis_service: AnalysisService) -> None:
    """Register all semantic analysis tools on the FastMCP instance."""

    @mcp.tool()
    async def get_supply_overview(
        cups: str,
        authorized_nif: str | None = None,
    ) -> dict[str, Any]:
        """Get a consolidated snapshot of a supply point.

        Combines supply metadata and contract details into a single response.
        The distributor code is discovered automatically — you only need the CUPS.

        Use this as the first step in any energy analysis workflow to get
        all the key information about a supply point in one call.

        Args:
            cups: CUPS identifier (e.g. ``ES0021000123456789AB``).
            authorized_nif: Optional NIF for third-party queries.
        """
        log = logger.bind(tool="get_supply_overview", cups=cups)
        try:
            result = await analysis_service.get_supply_overview(
                cups=cups, authorized_nif=authorized_nif
            )
            log.info("tool_success")
            return {"success": True, "data": result}
        except DatadisError as exc:
            log.warning("tool_error", error=exc.message)
            return {"success": False, **exc.to_dict()}

    @mcp.tool()
    async def get_energy_profile(
        cups: str,
        distributor_code: str,
        start_date: str,
        end_date: str,
        measurement_type: int = 0,
        point_type: int = 5,
        authorized_nif: str | None = None,
    ) -> dict[str, Any]:
        """Get aggregated consumption statistics for a supply point.

        Returns total, mean, max, min, and standard deviation of kWh readings,
        plus self-consumption metrics for solar installations. Ideal for
        summarising energy usage without processing the raw time-series.

        Args:
            cups: CUPS identifier.
            distributor_code: Distributor code. Get from ``get_supplies``.
            start_date: Start month ``YYYY/MM`` (e.g. ``"2024/01"``).
            end_date: End month ``YYYY/MM`` (e.g. ``"2024/12"``).
            measurement_type: ``0``=hourly (default), ``1``=quarter-hourly.
            point_type: Supply point type ``1``–``5`` (default ``5``).
            authorized_nif: Optional NIF for third-party queries.
        """
        log = logger.bind(tool="get_energy_profile", cups=cups)
        try:
            result = await analysis_service.get_energy_profile(
                cups=cups,
                distributor_code=distributor_code,
                start_date=start_date,
                end_date=end_date,
                measurement_type=measurement_type,
                point_type=point_type,
                authorized_nif=authorized_nif,
            )
            log.info("tool_success", total_kwh=result.get("total_kwh"))
            return {"success": True, "data": result}
        except DatadisError as exc:
            log.warning("tool_error", error=exc.message)
            return {"success": False, **exc.to_dict()}

    @mcp.tool()
    async def compare_periods(
        cups: str,
        distributor_code: str,
        current_start: str,
        current_end: str,
        previous_start: str,
        previous_end: str,
        measurement_type: int = 0,
        point_type: int = 5,
        authorized_nif: str | None = None,
    ) -> dict[str, Any]:
        """Compare energy consumption between two date ranges.

        Both periods are fetched concurrently. Returns kWh totals, delta,
        and a percentage variation with a human-readable trend label
        (``significant_increase``, ``slight_decrease``, etc.).

        Example — compare 2025 vs 2024::

            current_start="2025/01", current_end="2025/12"
            previous_start="2024/01", previous_end="2024/12"

        Args:
            cups: CUPS identifier.
            distributor_code: Distributor code.
            current_start / current_end: Reference period in ``YYYY/MM``.
            previous_start / previous_end: Comparison period in ``YYYY/MM``.
            measurement_type: ``0``=hourly (default).
            point_type: Supply point type (default ``5``).
            authorized_nif: Optional NIF for third-party queries.
        """
        log = logger.bind(tool="compare_periods", cups=cups)
        try:
            result = await analysis_service.compare_periods(
                cups=cups,
                distributor_code=distributor_code,
                current_start=current_start,
                current_end=current_end,
                previous_start=previous_start,
                previous_end=previous_end,
                measurement_type=measurement_type,
                point_type=point_type,
                authorized_nif=authorized_nif,
            )
            log.info("tool_success", delta_kwh=result.get("delta_kwh"))
            return {"success": True, "data": result}
        except DatadisError as exc:
            log.warning("tool_error", error=exc.message)
            return {"success": False, **exc.to_dict()}

    @mcp.tool()
    async def detect_anomalies(
        cups: str,
        distributor_code: str,
        start_date: str,
        end_date: str,
        threshold_sigma: float = 2.0,
        measurement_type: int = 0,
        point_type: int = 5,
        authorized_nif: str | None = None,
    ) -> dict[str, Any]:
        """Detect anomalous consumption readings using Z-score analysis.

        Flags records where consumption deviates more than ``threshold_sigma``
        standard deviations from the mean. Returns the anomaly list sorted
        by Z-score (highest first).

        Args:
            cups: CUPS identifier.
            distributor_code: Distributor code.
            start_date / end_date: Period in ``YYYY/MM`` format.
            threshold_sigma: Z-score threshold (default ``2.0``).
                             Increase to 3.0 for stricter detection.
            measurement_type: ``0``=hourly (default).
            point_type: Supply point type (default ``5``).
            authorized_nif: Optional NIF for third-party queries.
        """
        log = logger.bind(tool="detect_anomalies", cups=cups)
        try:
            result = await analysis_service.detect_anomalies(
                cups=cups,
                distributor_code=distributor_code,
                start_date=start_date,
                end_date=end_date,
                threshold_sigma=threshold_sigma,
                measurement_type=measurement_type,
                point_type=point_type,
                authorized_nif=authorized_nif,
            )
            log.info(
                "tool_success",
                anomaly_count=result.get("anomaly_count"),
                anomaly_pct=result.get("anomaly_pct"),
            )
            return {"success": True, "data": result}
        except DatadisError as exc:
            log.warning("tool_error", error=exc.message)
            return {"success": False, **exc.to_dict()}

    @mcp.tool()
    async def get_self_consumption_analysis(
        cups: str,
        distributor_code: str,
        start_date: str,
        end_date: str,
        measurement_type: int = 0,
        point_type: int = 5,
        authorized_nif: str | None = None,
    ) -> dict[str, Any]:
        """Analyse self-consumption metrics for a solar installation (CAU).

        Computes self-consumption ratio, grid dependency percentage, and
        surplus export ratio. Only meaningful for supply points with a
        self-consumption installation (CAU code present in the contract).

        Args:
            cups: CUPS identifier.
            distributor_code: Distributor code.
            start_date / end_date: Period in ``YYYY/MM`` format.
            measurement_type: ``0``=hourly (default).
            point_type: Supply point type (default ``5``).
            authorized_nif: Optional NIF for third-party queries.
        """
        log = logger.bind(tool="get_self_consumption_analysis", cups=cups)
        try:
            result = await analysis_service.get_self_consumption_analysis(
                cups=cups,
                distributor_code=distributor_code,
                start_date=start_date,
                end_date=end_date,
                measurement_type=measurement_type,
                point_type=point_type,
                authorized_nif=authorized_nif,
            )
            log.info("tool_success", has_data=result.get("has_self_consumption_data"))
            return {"success": True, "data": result}
        except DatadisError as exc:
            log.warning("tool_error", error=exc.message)
            return {"success": False, **exc.to_dict()}

    @mcp.tool()
    async def executive_energy_report(
        cups: str,
        year: str,
        authorized_nif: str | None = None,
    ) -> dict[str, Any]:
        """Generate a full executive energy report for a supply point.

        Orchestrates supply overview + annual energy profile + max power data
        into a single comprehensive report with actionable recommendations.

        This is the highest-level tool — ideal for generating annual energy
        summaries or preparing briefings.

        Args:
            cups: CUPS identifier.
            year: 4-digit year (e.g. ``"2024"``).
            authorized_nif: Optional NIF for third-party queries.
        """
        log = logger.bind(tool="executive_energy_report", cups=cups, year=year)
        try:
            result = await analysis_service.executive_energy_report(
                cups=cups,
                year=year,
                authorized_nif=authorized_nif,
            )
            log.info(
                "tool_success",
                total_kwh=result.get("energy_profile", {}).get("total_kwh"),
                recommendations=len(result.get("recommendations", [])),
            )
            return {"success": True, "data": result}
        except DatadisError as exc:
            log.warning("tool_error", error=exc.message)
            return {"success": False, **exc.to_dict()}
