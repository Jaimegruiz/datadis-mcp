"""Supply groups domain models."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class Group(BaseModel):
    """A supply group as returned by GET /api-private/api/get-groups-v2."""

    model_config = ConfigDict(populate_by_name=True, extra="allow")

    name: str = Field(default="", alias="name")
    description: str = Field(default="", alias="description")
