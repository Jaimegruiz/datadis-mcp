"""MCP prompt: executive_energy_report — informe ejecutivo anual."""
from __future__ import annotations

from fastmcp import FastMCP


def register_prompts(mcp: FastMCP) -> None:
    """Register the ``executive_energy_report`` prompt."""

    @mcp.prompt()
    async def executive_energy_report(
        cups: str,
        year: str = "2024",
    ) -> str:
        """Generate a structured prompt for a full executive energy report.

        Guides the agent to call ``executive_energy_report`` tool and format
        the result as a business-ready report.

        Args:
            cups: CUPS identifier.
            year: Calendar year (default ``"2024"``).
        """
        return f"""You are a senior energy consultant preparing an executive report.

## Objective
Generate a comprehensive energy report for supply point {cups!r}, year {year}.

## Step 1 — Fetch data
Call `executive_energy_report` with:
- cups: "{cups}"
- year: "{year}"

## Step 2 — Structure your report

### EXECUTIVE SUMMARY (3 sentences max)
High-level consumption, cost trend, and main finding.

### 1. Supply Point Information
- CUPS, address, distributor, tariff type
- Contracted power per period (kW)
- Marketer, contract dates

### 2. Annual Consumption
- Total kWh consumed in {year}
- Monthly average kWh
- Peak hour and minimum hour
- Comparison to contracted power profile

### 3. Maximum Power Demand
- Recorded peak (kW) vs contracted peak (kW)
- Risk of overage penalties? (peak > 105% of contracted)
- Recommendation on contract resizing

### 4. Trends and Anomalies
- Consumption variability (std deviation / mean)
- Any notable anomalies or irregular patterns

### 5. Self-Consumption (if applicable)
- Total generation, self-consumed energy, and surplus
- Self-consumption ratio (%)
- Grid dependency reduction

### 6. Recommendations
List 3-5 specific, prioritised actions with expected impact.
Format: **[Priority: HIGH/MED/LOW]** Description.

### 7. Key Metrics Table
| Metric | Value |
|--------|-------|
| Total consumption | X kWh |
| Annual avg hourly | X kWh |
| Peak power | X kW |
| Contracted power | X kW |
| Real readings | X% |

Keep the report professional, data-driven, and under 800 words.
"""
