"""MCP prompt: compare_years — comparación de consumo entre dos años."""
from __future__ import annotations

from fastmcp import FastMCP


def register_prompts(mcp: FastMCP) -> None:
    """Register the ``compare_years`` prompt."""

    @mcp.prompt()
    async def compare_years(
        cups: str,
        distributor_code: str,
        current_year: str = "2025",
        previous_year: str = "2024",
    ) -> str:
        """Generate a structured prompt for a year-over-year consumption comparison.

        Guides the agent to call ``compare_periods`` and interpret the results
        in a business context.

        Args:
            cups: CUPS identifier.
            distributor_code: Distributor code (from ``get_supplies``).
            current_year: Reference year (default ``"2025"``).
            previous_year: Baseline year for comparison (default ``"2024"``).
        """
        return f"""You are an energy analyst. Compare electricity consumption for supply
point {cups!r} between {current_year} and {previous_year}.

## Step 1 — Fetch comparison data
Call `compare_periods` with:
- cups: "{cups}"
- distributor_code: "{distributor_code}"
- current_start: "{current_year}/01"
- current_end: "{current_year}/12"
- previous_start: "{previous_year}/01"
- previous_end: "{previous_year}/12"

## Step 2 — Interpret results

Write a concise comparison report:

### Year-over-Year Comparison: {previous_year} → {current_year}

**Summary**
- {previous_year} total: X kWh
- {current_year} total: X kWh
- Change: +/- X kWh (X%)
- Trend: [significant_increase / slight_increase / slight_decrease / significant_decrease]

**Analysis**
- What drove the change? (seasonal patterns, new equipment, occupancy changes)
- Is this trend within expected bounds for the supply type?

**Context**
- Note if data completeness differs between years (record counts)
- Flag if comparison is partial (e.g. current year incomplete)

**Recommendation**
- One specific action based on the trend observed.

Be concise. Lead with the key number (% change). Use plain language.
"""
