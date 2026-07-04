"""AnalysisService — semantic energy analysis built on top of EnergyService.

All methods return plain ``dict[str, Any]`` — they are already optimised for
LLM consumption (minimal token count, human-readable keys).

Design decisions
----------------
* Uses Python's ``statistics`` stdlib — no extra dependencies.
* ``get_supply_overview`` discovers distributor_code automatically from the
  supplies list; raises ``DatadisNotFoundError`` if the CUPS is not found.
* Statistical outliers in ``detect_anomalies`` use a configurable sigma
  threshold (default 2.0) — simple and deterministic.
* All date strings follow the Datadis format: ``YYYY/MM``.
"""
from __future__ import annotations

import statistics
from typing import Any

import structlog

from exceptions import DatadisNotFoundError
from services.energy_service import EnergyService

logger = structlog.get_logger(__name__)


class AnalysisService:
    """High-level semantic analysis built on top of EnergyService."""

    def __init__(self, energy_service: EnergyService) -> None:
        self._energy = energy_service
        self._log = logger.bind(component="analysis_service")

    # ── Supply Overview ───────────────────────────────────────────────────────

    async def get_supply_overview(
        self,
        cups: str,
        authorized_nif: str | None = None,
    ) -> dict[str, Any]:
        """Consolidated snapshot of a supply point.

        Combines data from supplies list + contract detail. The distributor
        code is discovered automatically from the supplies list.

        Args:
            cups: CUPS identifier to look up.
            authorized_nif: Optional NIF for third-party queries.

        Returns:
            Dict with supply metadata, contract info, and self-consumption flag.

        Raises:
            DatadisNotFoundError: if the CUPS is not in the supplies list.
        """
        supplies_resp = await self._energy.get_supplies(authorized_nif=authorized_nif)

        supply = next((s for s in supplies_resp.supplies if s.cups == cups), None)
        if supply is None:
            raise DatadisNotFoundError(
                f"CUPS {cups!r} not found in the account's supply list"
            )

        contract_resp = await self._energy.get_contract(
            cups=cups,
            distributor_code=supply.distributor_code,
            authorized_nif=authorized_nif,
        )
        contract = contract_resp.first

        return {
            "cups": cups,
            "address": supply.address,
            "province": supply.province,
            "municipality": supply.municipality,
            "postal_code": supply.postal_code,
            "distributor": supply.distributor,
            "distributor_code": supply.distributor_code,
            "point_type": supply.point_type,
            "valid_date_from": supply.valid_date_from,
            "valid_date_to": supply.valid_date_to,
            "contract": {
                "marketer": contract.marketer if contract else None,
                "access_fare": contract.access_fare if contract else None,
                "contracted_power_kw": contract.contracted_power_kw if contract else [],
                "start_date": contract.start_date if contract else None,
                "end_date": contract.end_date if contract else None,
                "has_self_consumption": contract.has_self_consumption if contract else False,
                "cau": contract.cau if contract else None,
                "installed_capacity_kw": contract.installed_capacity_kw if contract else None,
            },
        }

    # ── Energy Profile ────────────────────────────────────────────────────────

    async def get_energy_profile(
        self,
        cups: str,
        distributor_code: str,
        start_date: str,
        end_date: str,
        measurement_type: int = 0,
        point_type: int = 5,
        authorized_nif: str | None = None,
    ) -> dict[str, Any]:
        """Consumption statistics for a supply point over a date range.

        Args:
            cups: CUPS identifier.
            distributor_code: Distributor code.
            start_date: Start month in ``YYYY/MM`` format.
            end_date: End month in ``YYYY/MM`` format.
            measurement_type: 0=hourly (default), 1=quarter-hourly.
            point_type: Supply point type (default 5).
            authorized_nif: Optional third-party NIF.

        Returns:
            Dict with total, mean, max, min, std_dev, record count, and
            self-consumption totals if the data is available.
        """
        resp = await self._energy.get_consumption(
            cups=cups,
            distributor_code=distributor_code,
            start_date=start_date,
            end_date=end_date,
            measurement_type=measurement_type,
            point_type=point_type,
            authorized_nif=authorized_nif,
        )

        records = resp.time_curve
        if not records:
            return {
                "cups": cups,
                "period": {"start": start_date, "end": end_date},
                "total_kwh": 0.0,
                "mean_kwh": 0.0,
                "max_kwh": 0.0,
                "min_kwh": 0.0,
                "std_dev_kwh": 0.0,
                "record_count": 0,
                "real_readings_pct": 0.0,
                "has_self_consumption": False,
                "total_generation_kwh": None,
                "total_self_consumption_kwh": None,
                "total_surplus_kwh": None,
            }

        kwh_values = [r.consumption_kwh for r in records]
        real_count = sum(1 for r in records if r.is_real)

        has_gen = any(r.generation_energy_kwh is not None for r in records)
        total_gen = sum(r.generation_energy_kwh or 0.0 for r in records) if has_gen else None
        total_sc = sum(r.self_consumption_energy_kwh or 0.0 for r in records) if has_gen else None
        total_surplus = sum(r.surplus_energy_kwh or 0.0 for r in records) if has_gen else None

        std = statistics.stdev(kwh_values) if len(kwh_values) > 1 else 0.0

        return {
            "cups": cups,
            "period": {"start": start_date, "end": end_date},
            "total_kwh": round(sum(kwh_values), 3),
            "mean_kwh": round(statistics.mean(kwh_values), 3),
            "max_kwh": round(max(kwh_values), 3),
            "min_kwh": round(min(kwh_values), 3),
            "std_dev_kwh": round(std, 3),
            "record_count": len(records),
            "real_readings_pct": round(real_count / len(records) * 100, 1),
            "has_self_consumption": has_gen,
            "total_generation_kwh": round(total_gen, 3) if total_gen is not None else None,
            "total_self_consumption_kwh": round(total_sc, 3) if total_sc is not None else None,
            "total_surplus_kwh": round(total_surplus, 3) if total_surplus is not None else None,
        }

    # ── Compare Periods ───────────────────────────────────────────────────────

    async def compare_periods(
        self,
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
        """Compare consumption between two date ranges.

        Args:
            cups: CUPS identifier.
            distributor_code: Distributor code.
            current_start / current_end: Reference period (e.g. ``2025/01`` / ``2025/12``).
            previous_start / previous_end: Comparison period (e.g. ``2024/01`` / ``2024/12``).
            measurement_type: 0=hourly (default).
            point_type: Supply point type (default 5).
            authorized_nif: Optional third-party NIF.

        Returns:
            Dict with kWh for each period, delta, and percentage variation.
        """
        current_resp, previous_resp = await _gather(
            self._energy.get_consumption(
                cups=cups,
                distributor_code=distributor_code,
                start_date=current_start,
                end_date=current_end,
                measurement_type=measurement_type,
                point_type=point_type,
                authorized_nif=authorized_nif,
            ),
            self._energy.get_consumption(
                cups=cups,
                distributor_code=distributor_code,
                start_date=previous_start,
                end_date=previous_end,
                measurement_type=measurement_type,
                point_type=point_type,
                authorized_nif=authorized_nif,
            ),
        )

        current_kwh = current_resp.total_kwh
        previous_kwh = previous_resp.total_kwh
        delta_kwh = current_kwh - previous_kwh
        variation_pct = (delta_kwh / previous_kwh * 100) if previous_kwh != 0 else None

        return {
            "cups": cups,
            "current_period": {
                "start": current_start,
                "end": current_end,
                "total_kwh": round(current_kwh, 3),
                "records": current_resp.record_count,
            },
            "previous_period": {
                "start": previous_start,
                "end": previous_end,
                "total_kwh": round(previous_kwh, 3),
                "records": previous_resp.record_count,
            },
            "delta_kwh": round(delta_kwh, 3),
            "variation_pct": round(variation_pct, 2) if variation_pct is not None else None,
            "trend": _trend_label(variation_pct),
        }

    # ── Detect Anomalies ──────────────────────────────────────────────────────

    async def detect_anomalies(
        self,
        cups: str,
        distributor_code: str,
        start_date: str,
        end_date: str,
        threshold_sigma: float = 2.0,
        measurement_type: int = 0,
        point_type: int = 5,
        authorized_nif: str | None = None,
    ) -> dict[str, Any]:
        """Detect consumption anomalies using a Z-score threshold.

        Records with ``|z_score| > threshold_sigma`` are flagged as anomalies.

        Args:
            cups: CUPS identifier.
            distributor_code: Distributor code.
            start_date / end_date: Period in ``YYYY/MM`` format.
            threshold_sigma: Z-score threshold (default 2.0).
            measurement_type: 0=hourly (default).
            point_type: Supply point type (default 5).
            authorized_nif: Optional third-party NIF.

        Returns:
            Dict with statistical summary and list of anomalous records.
        """
        resp = await self._energy.get_consumption(
            cups=cups,
            distributor_code=distributor_code,
            start_date=start_date,
            end_date=end_date,
            measurement_type=measurement_type,
            point_type=point_type,
            authorized_nif=authorized_nif,
        )

        records = resp.time_curve
        if len(records) < 2:
            return {
                "cups": cups,
                "period": {"start": start_date, "end": end_date},
                "mean_kwh": 0.0,
                "std_dev_kwh": 0.0,
                "threshold_sigma": threshold_sigma,
                "anomalies": [],
                "anomaly_count": 0,
                "anomaly_pct": 0.0,
                "message": "Not enough records for anomaly detection.",
            }

        kwh_values = [r.consumption_kwh for r in records]
        mean = statistics.mean(kwh_values)
        std = statistics.stdev(kwh_values)

        anomalies: list[dict[str, Any]] = []
        if std > 0:
            for rec in records:
                z = abs(rec.consumption_kwh - mean) / std
                if z > threshold_sigma:
                    anomalies.append({
                        "datetime": rec.datetime_str,
                        "consumption_kwh": round(rec.consumption_kwh, 3),
                        "z_score": round(z, 2),
                    })

        anomaly_pct = len(anomalies) / len(records) * 100

        return {
            "cups": cups,
            "period": {"start": start_date, "end": end_date},
            "mean_kwh": round(mean, 3),
            "std_dev_kwh": round(std, 3),
            "threshold_sigma": threshold_sigma,
            "anomalies": sorted(anomalies, key=lambda x: x["z_score"], reverse=True),
            "anomaly_count": len(anomalies),
            "anomaly_pct": round(anomaly_pct, 2),
        }

    # ── Self-Consumption Analysis ─────────────────────────────────────────────

    async def get_self_consumption_analysis(
        self,
        cups: str,
        distributor_code: str,
        start_date: str,
        end_date: str,
        measurement_type: int = 0,
        point_type: int = 5,
        authorized_nif: str | None = None,
    ) -> dict[str, Any]:
        """Analyse self-consumption metrics for a solar installation.

        Requires consumption data that includes generation and self-consumption
        fields (only available for CAU installations).

        Returns:
            Dict with self-consumption ratio, grid dependency, and surplus ratios.
        """
        resp = await self._energy.get_consumption(
            cups=cups,
            distributor_code=distributor_code,
            start_date=start_date,
            end_date=end_date,
            measurement_type=measurement_type,
            point_type=point_type,
            authorized_nif=authorized_nif,
        )

        records = resp.time_curve
        has_data = any(r.generation_energy_kwh is not None for r in records)

        total_consumption = sum(r.consumption_kwh for r in records)
        total_generation = sum(r.generation_energy_kwh or 0.0 for r in records)
        total_self_consumption = sum(r.self_consumption_energy_kwh or 0.0 for r in records)
        total_surplus = sum(r.surplus_energy_kwh or 0.0 for r in records)

        self_consumption_ratio = (
            (total_self_consumption / total_generation * 100)
            if has_data and total_generation > 0
            else None
        )
        grid_dependency = (
            ((total_consumption - total_self_consumption) / total_consumption * 100)
            if has_data and total_consumption > 0
            else None
        )
        surplus_ratio = (
            (total_surplus / total_generation * 100)
            if has_data and total_generation > 0
            else None
        )

        return {
            "cups": cups,
            "period": {"start": start_date, "end": end_date},
            "has_self_consumption_data": has_data,
            "total_consumption_kwh": round(total_consumption, 3),
            "total_generation_kwh": round(total_generation, 3) if has_data else None,
            "total_self_consumption_kwh": round(total_self_consumption, 3) if has_data else None,
            "total_surplus_kwh": round(total_surplus, 3) if has_data else None,
            "self_consumption_ratio_pct": round(self_consumption_ratio, 1)
            if self_consumption_ratio is not None
            else None,
            "grid_dependency_pct": round(grid_dependency, 1)
            if grid_dependency is not None
            else None,
            "surplus_ratio_pct": round(surplus_ratio, 1) if surplus_ratio is not None else None,
        }

    # ── Executive Energy Report ───────────────────────────────────────────────

    async def executive_energy_report(
        self,
        cups: str,
        year: str,
        authorized_nif: str | None = None,
    ) -> dict[str, Any]:
        """Full executive energy report for a CUPS over a calendar year.

        Orchestrates: supply overview + energy profile + max power.
        The distributor_code is discovered from the supply overview.

        Args:
            cups: CUPS identifier.
            year: 4-digit year string (e.g. ``"2024"``).
            authorized_nif: Optional third-party NIF.

        Returns:
            Comprehensive dict with overview, energy stats, power peaks,
            and a list of generated recommendations.
        """
        start_date = f"{year}/01"
        end_date = f"{year}/12"

        overview = await self.get_supply_overview(cups=cups, authorized_nif=authorized_nif)
        distributor_code: str = overview["distributor_code"]
        point_type: int = overview.get("point_type") or 5

        profile, max_power_resp = await _gather(
            self.get_energy_profile(
                cups=cups,
                distributor_code=distributor_code,
                start_date=start_date,
                end_date=end_date,
                point_type=point_type,
                authorized_nif=authorized_nif,
            ),
            self._energy.get_max_power(
                cups=cups,
                distributor_code=distributor_code,
                start_date=start_date,
                end_date=end_date,
                authorized_nif=authorized_nif,
            ),
        )

        peak_power = max_power_resp.peak_power
        contracted_powers: list[float] = overview["contract"].get("contracted_power_kw", [])

        recommendations = _generate_recommendations(
            profile=profile,
            peak_power=peak_power,
            contracted_powers=contracted_powers,
        )

        return {
            "cups": cups,
            "year": year,
            "overview": overview,
            "energy_profile": profile,
            "max_power": {
                "peak_kw": round(peak_power, 2) if peak_power is not None else None,
                "records": [
                    {
                        "datetime": r.datetime_str,
                        "max_power_kw": r.max_power,
                        "period": r.period,
                    }
                    for r in max_power_resp.max_power
                ],
            },
            "recommendations": recommendations,
        }


# ── Helpers ───────────────────────────────────────────────────────────────────

async def _gather(coro_a: Any, coro_b: Any) -> tuple[Any, Any]:
    """Run two coroutines concurrently and return both results."""
    import asyncio
    return await asyncio.gather(coro_a, coro_b)


def _trend_label(variation_pct: float | None) -> str:
    if variation_pct is None:
        return "unknown"
    if variation_pct > 10:
        return "significant_increase"
    if variation_pct > 0:
        return "slight_increase"
    if variation_pct > -10:
        return "slight_decrease"
    return "significant_decrease"


def _generate_recommendations(
    profile: dict[str, Any],
    peak_power: float | None,
    contracted_powers: list[float],
) -> list[str]:
    """Generate simple, actionable recommendations from consumption data."""
    recs: list[str] = []
    total_kwh: float = profile.get("total_kwh") or 0.0
    std_dev: float = profile.get("std_dev_kwh") or 0.0
    mean_kwh: float = profile.get("mean_kwh") or 1.0

    # High variability → possible inefficiency
    if mean_kwh > 0 and std_dev / mean_kwh > 1.5:
        recs.append(
            "High consumption variability detected. Review off-peak usage or "
            "appliance schedules to smooth the load curve."
        )

    # Peak power vs. contracted power
    if peak_power is not None and contracted_powers:
        max_contracted = max(contracted_powers)
        if peak_power > max_contracted * 0.95:
            recs.append(
                f"Recorded peak power ({peak_power:.1f} kW) is close to or exceeds "
                f"contracted power ({max_contracted:.1f} kW). Consider upgrading the "
                "contract or shifting high-power appliances off-peak."
            )
        elif peak_power < max_contracted * 0.50:
            recs.append(
                f"Peak power ({peak_power:.1f} kW) is well below contracted power "
                f"({max_contracted:.1f} kW). Reducing contracted power could lower "
                "fixed charges."
            )

    # Zero consumption → data or metering issue
    if total_kwh == 0.0:
        recs.append(
            "No consumption recorded for this period. Verify the meter is active "
            "and data has been submitted by the distributor."
        )

    # Self-consumption available
    if profile.get("has_self_consumption"):
        sc_ratio = profile.get("total_self_consumption_kwh") or 0
        gen = profile.get("total_generation_kwh") or 1
        if gen > 0 and sc_ratio / gen < 0.5:
            recs.append(
                "Self-consumption ratio is below 50 %. Consider adding battery "
                "storage to increase self-consumption and reduce grid dependency."
            )

    if not recs:
        recs.append(
            "Consumption looks nominal. Continue monitoring monthly to detect "
            "gradual increases early."
        )

    return recs
