"""Shared/common domain types for Datadis models."""
from __future__ import annotations

from enum import IntEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class MeasurementType(IntEnum):
    """Consumption curve resolution."""

    HOURLY = 0
    QUARTER_HOURLY = 1


class DistributorError(BaseModel):
    """Error returned by a specific distributor within an otherwise-200 response.

    Datadis returns errors per-distributor when a multi-distributor query
    partially fails. The exact schema is not officially documented, so
    ``extra="allow"`` captures any additional fields.
    """

    model_config = ConfigDict(populate_by_name=True, extra="allow")

    distributor_code: str | None = Field(default=None, alias="distributorCode")
    error: str | None = Field(default=None, alias="error")
    description: str | None = Field(default=None, alias="description")

    @property
    def message(self) -> str:
        return (
            self.error
            or self.description
            or f"Error from distributor {self.distributor_code or 'unknown'}"
        )


# Type alias used across response models
DistributorErrors = list[dict[str, Any]]
