"""Maximum power domain models."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class MaxPowerRecord(BaseModel):
    """A single maximum-power reading for a billing period."""

    model_config = ConfigDict(populate_by_name=True, extra="allow")

    date: str = Field(..., alias="date")
    time: str = Field(..., alias="time")
    max_power: float = Field(default=0.0, alias="maxPower")
    period: str | None = Field(default=None, alias="period")

    @property
    def datetime_str(self) -> str:
        return f"{self.date} {self.time}"


class MaxPowerResponse(BaseModel):
    """Top-level response from GET /api-private/api/get-max-power-v2."""

    model_config = ConfigDict(populate_by_name=True)

    max_power: list[MaxPowerRecord] = Field(
        default_factory=list, alias="maxPower"
    )
    distributor_errors: list[dict[str, Any]] = Field(
        default_factory=list, alias="distributorError"
    )

    @property
    def peak_power(self) -> float | None:
        """Return the highest power reading across all records, or None."""
        if not self.max_power:
            return None
        return max(r.max_power for r in self.max_power)

    @property
    def has_errors(self) -> bool:
        return len(self.distributor_errors) > 0
