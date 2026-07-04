"""MCP prompt: analyse_supply — guía de análisis completo de un CUPS."""
from __future__ import annotations

from fastmcp import FastMCP


def register_prompts(mcp: FastMCP) -> None:
    """Register the ``analyse_supply`` prompt."""

    @mcp.prompt()
    async def analyse_supply(
        cups: str,
        start_date: str = "2024/01",
        end_date: str = "2024/12",
    ) -> str:
        """Generate a structured prompt to perform a full analysis of a supply point.

        This prompt guides the agent to call the right tools in the right order:
        1. ``get_supply_overview`` — metadata and contract details.
        2. ``get_energy_profile`` — aggregated consumption statistics.
        3. ``get_max_power`` — peak power demand.

        Args:
            cups: CUPS identifier to analyse.
            start_date: Start month ``YYYY/MM`` (default ``2024/01``).
            end_date: End month ``YYYY/MM`` (default ``2024/12``).
        """
        return f"""You are an energy analyst. Perform a complete analysis of supply point {cups!r}.

Follow these steps in order:

## Step 1 — Get supply overview
Call `get_supply_overview` with:
- cups: "{cups}"

This will return address, distributor, contract type, contracted power (kW),
and self-consumption info.

## Step 2 — Get energy profile
Using the `distributor_code` from Step 1, call `get_energy_profile` with:
- cups: "{cups}"
- distributor_code: <from step 1>
- start_date: "{start_date}"
- end_date: "{end_date}"

This returns total kWh, mean, max, min, std deviation, and real readings %.

## Step 3 — Get max power
Call `get_max_power` with:
- cups: "{cups}"
- distributor_code: <from step 1>
- start_date: "{start_date}"
- end_date: "{end_date}"

This returns the peak demand (kW) registered each billing period.

## Step 4 — Compile your report
Write a concise analysis covering:
1. **Supply summary**: address, distributor, tariff, contracted power.
2. **Consumption**: total kWh, average hourly consumption, peak vs. mean ratio.
3. **Power demand**: recorded peak vs. contracted power — is resizing advisable?
4. **Data quality**: percentage of real (non-estimated) readings.
5. **Recommendations**: 2-3 specific, actionable improvements.

Use bullet points. Be concise. Highlight key numbers.
"""
