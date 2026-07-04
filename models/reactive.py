"""Reactive energy domain models."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ReactiveEnergyRecord(BaseModel):
    """Reactive energy values broken down by billing period (P1–P6) for one day."""

    model_config = ConfigDict(populate_by_name=True, extra="allow")

    date: str = Field(..., alias="date")
    energy_p1: float | None = Field(default=None, alias="energy_p1")
    energy_p2: float | None = Field(default=None, alias="energy_p2")
    energy_p3: float | None = Field(default=None, alias="energy_p3")
    energy_p4: float | None = Field(default=None, alias="energy_p4")
    energy_p5: float | None = Field(default=None, alias="energy_p5")
    energy_p6: float | None = Field(default=None, alias="energy_p6")

    @property
    def total(self) -> float:
        """Sum of all non-null period values."""
        values = [
            self.energy_p1,
            self.energy_p2,
            self.energy_p3,
            self.energy_p4,
            self.energy_p5,
            self.energy_p6,
        ]
        return sum(v for v in values if v is not None)


class ReactiveEnergyData(BaseModel):
    """The ``reactiveEnergy`` payload within the API response."""

    model_config = ConfigDict(populate_by_name=True, extra="allow")

    cups: str = Field(default="", alias="cups")
    energy: list[ReactiveEnergyRecord] = Field(default_factory=list, alias="energy")
    code: str | None = Field(default=None, alias="code")
    code_desc: str | None = Field(default=None, alias="code_desc")

    @property
    def total_kwh(self) -> float:
        """Total reactive energy across all days and periods."""
        return sum(r.total for r in self.energy)


class ReactiveResponse(BaseModel):
    """Top-level response from GET /api-private/api/get-reactive-data-v2."""

    model_config = ConfigDict(populate_by_name=True)

    reactive_energy: ReactiveEnergyData | None = Field(
        default=None, alias="reactiveEnergy"
    )
    distributor_errors: list[dict[str, Any]] = Field(
        default_factory=list, alias="distributorError"
    )

    @property
    def has_errors(self) -> bool:
        return len(self.distributor_errors) > 0
