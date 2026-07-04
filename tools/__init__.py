"""Tools package — MCP tool registration.

Each module exposes a `register_tools` function that accepts the FastMCP
instance and the required services. All registration happens inside
`_startup()` in server.py — never at module import time.
"""
from __future__ import annotations

from fastmcp import FastMCP

from services.analysis_service import AnalysisService
from services.energy_service import EnergyService


def register_all_tools(
    mcp: FastMCP,
    energy_service: EnergyService,
    analysis_service: AnalysisService,
) -> None:
    """Register every MCP tool on the given FastMCP instance."""
    from tools import (
        consumption,
        contracts,
        distributors,
        groups,
        max_power,
        reactive,
        semantic,
        supplies,
    )

    supplies.register_tools(mcp, energy_service)
    contracts.register_tools(mcp, energy_service)
    consumption.register_tools(mcp, energy_service)
    max_power.register_tools(mcp, energy_service)
    reactive.register_tools(mcp, energy_service)
    distributors.register_tools(mcp, energy_service)
    groups.register_tools(mcp, energy_service)
    semantic.register_tools(mcp, analysis_service)


__all__ = ["register_all_tools"]
