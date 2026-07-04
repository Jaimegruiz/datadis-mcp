"""Distributor domain models."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class DistributorExistence(BaseModel):
    """Inner payload of the distributors response."""

    model_config = ConfigDict(populate_by_name=True, extra="allow")

    distributor_codes: list[str] = Field(
        default_factory=list, alias="distributorCodes"
    )


class DistributorsResponse(BaseModel):
    """Top-level response from GET /api-private/api/get-distributors-with-supplies-v2."""

    model_config = ConfigDict(populate_by_name=True)

    dist_existence_user: DistributorExistence = Field(
        default_factory=DistributorExistence,
        alias="distExistenceUser",
    )
    distributor_errors: list[dict[str, Any]] = Field(
        default_factory=list, alias="distributorError"
    )

    @property
    def codes(self) -> list[str]:
        """Shorthand access to the list of distributor codes."""
        return self.dist_existence_user.distributor_codes

    @property
    def has_errors(self) -> bool:
        return len(self.distributor_errors) > 0
