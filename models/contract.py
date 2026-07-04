"""Contract domain models."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class Contract(BaseModel):
    """Contract detail for a supply point as returned by get-contract-detail-v2."""

    model_config = ConfigDict(populate_by_name=True, extra="allow")

    cups: str = Field(default="", alias="cups")
    distributor: str = Field(default="", alias="distributor")
    marketer: str = Field(default="", alias="marketer")
    tension: str | None = Field(default=None, alias="tension")
    access_fare: str | None = Field(default=None, alias="accessFare")
    # List of contracted power values per period (kW), e.g. [3.45, 3.45, 3.45]
    contracted_power_kw: list[float] = Field(default_factory=list, alias="contractedPowerkW")
    code_fare: str | None = Field(default=None, alias="codeFare")
    mode_power_control: str | None = Field(default=None, alias="modePowerControl")
    start_date: str | None = Field(default=None, alias="startDate")
    end_date: str | None = Field(default=None, alias="endDate")
    # Self-consumption fields (only populated for installations with CAU)
    self_consumption_type_code: str | None = Field(
        default=None, alias="selfConsumptionTypeCode"
    )
    cau: str | None = Field(default=None, alias="cau")
    installed_capacity_kw: float | None = Field(default=None, alias="installedCapacityKW")
    max_power_install: float | None = Field(default=None, alias="maxPowerInstall")

    @property
    def has_self_consumption(self) -> bool:
        """True if this supply has a self-consumption installation (CAU)."""
        return bool(self.cau)


class ContractResponse(BaseModel):
    """Top-level response from GET /api-private/api/get-contract-detail-v2.

    Note: The API returns ``"contract"`` as a list even when requesting a
    single CUPS. Use ``first`` for the common single-supply case.
    """

    model_config = ConfigDict(populate_by_name=True)

    contract: list[Contract] = Field(default_factory=list, alias="contract")
    distributor_errors: list[dict[str, Any]] = Field(
        default_factory=list, alias="distributorError"
    )

    @property
    def first(self) -> Contract | None:
        """Return the first contract, or None if the list is empty."""
        return self.contract[0] if self.contract else None

    @property
    def has_errors(self) -> bool:
        return len(self.distributor_errors) > 0
