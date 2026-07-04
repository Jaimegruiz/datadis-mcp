"""Supply point domain models."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class Supply(BaseModel):
    """A single supply point (CUPS) as returned by get-supplies-v2."""

    model_config = ConfigDict(populate_by_name=True, extra="allow")

    cups: str = Field(..., alias="cups")
    address: str = Field(default="", alias="address")
    postal_code: str = Field(default="", alias="postalCode")
    province: str = Field(default="", alias="province")
    municipality: str = Field(default="", alias="municipality")
    distributor: str = Field(default="", alias="distributor")
    distributor_code: str = Field(default="", alias="distributorCode")
    point_type: int = Field(default=0, alias="pointType")
    valid_date_from: str | None = Field(default=None, alias="validDateFrom")
    valid_date_to: str | None = Field(default=None, alias="validDateTo")


class SuppliesResponse(BaseModel):
    """Top-level response from GET /api-private/api/get-supplies-v2."""

    model_config = ConfigDict(populate_by_name=True)

    supplies: list[Supply] = Field(default_factory=list, alias="supplies")
    distributor_errors: list[dict[str, Any]] = Field(
        default_factory=list, alias="distributorError"
    )

    @property
    def has_errors(self) -> bool:
        return len(self.distributor_errors) > 0
