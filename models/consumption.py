"""Consumption curve domain models."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from models.common import MeasurementType


class ConsumptionRecord(BaseModel):
    """A single data point in the consumption time-curve."""

    model_config = ConfigDict(populate_by_name=True, extra="allow")

    date: str = Field(..., alias="date")
    time: str = Field(..., alias="time")
    consumption_kwh: float = Field(default=0.0, alias="consumptionKWh")
    obtain_method: str | None = Field(default=None, alias="obtainMethod")
    # Self-consumption fields — only present for CAU installations
    surplus_energy_kwh: float | None = Field(default=None, alias="surplusEnergyKWh")
    generation_energy_kwh: float | None = Field(default=None, alias="generationEnergyKWh")
    self_consumption_energy_kwh: float | None = Field(
        default=None, alias="selfConsumptionEnergyKWh"
    )

    @property
    def datetime_str(self) -> str:
        """Combine date and time for display (e.g. '2024/01/15 01:00')."""
        return f"{self.date} {self.time}"

    @property
    def is_real(self) -> bool:
        """True if the reading is a real meter value (obtainMethod == 'R')."""
        return self.obtain_method == "R"


class ConsumptionResponse(BaseModel):
    """Top-level response from GET /api-private/api/get-consumption-data-v2."""

    model_config = ConfigDict(populate_by_name=True)

    time_curve: list[ConsumptionRecord] = Field(
        default_factory=list, alias="timeCurve"
    )
    distributor_errors: list[dict[str, Any]] = Field(
        default_factory=list, alias="distributorError"
    )

    @property
    def total_kwh(self) -> float:
        """Sum of all consumption records in kWh."""
        return sum(r.consumption_kwh for r in self.time_curve)

    @property
    def has_errors(self) -> bool:
        return len(self.distributor_errors) > 0

    @property
    def record_count(self) -> int:
        return len(self.time_curve)


__all__ = ["ConsumptionRecord", "ConsumptionResponse", "MeasurementType"]
