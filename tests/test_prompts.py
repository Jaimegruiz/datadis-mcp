"""Tests for prompts/ package."""
from __future__ import annotations

import pytest
from fastmcp import FastMCP


@pytest.fixture
def mcp() -> FastMCP:
    return FastMCP("test")


class TestAnalyseSupplyPrompt:
    async def test_prompt_registered(self, mcp: FastMCP) -> None:
        from prompts.analyse_supply import register_prompts
        register_prompts(mcp)

        prompts = await mcp.list_prompts()
        names = [p.name for p in prompts]
        assert "analyse_supply" in names

    async def test_prompt_contains_cups(self, mcp: FastMCP) -> None:
        from prompts.analyse_supply import register_prompts
        register_prompts(mcp)

        result = await mcp.render_prompt("analyse_supply", {"cups": "ES0021000123456789AB"})
        text = result.messages[0].content.text
        assert "ES0021000123456789AB" in text

    async def test_prompt_mentions_key_tools(self, mcp: FastMCP) -> None:
        from prompts.analyse_supply import register_prompts
        register_prompts(mcp)

        result = await mcp.render_prompt("analyse_supply", {"cups": "ES001"})
        text = result.messages[0].content.text
        assert "get_supply_overview" in text
        assert "get_energy_profile" in text
        assert "get_max_power" in text

    async def test_prompt_accepts_custom_dates(self, mcp: FastMCP) -> None:
        from prompts.analyse_supply import register_prompts
        register_prompts(mcp)

        result = await mcp.render_prompt(
            "analyse_supply",
            {"cups": "ES001", "start_date": "2023/01", "end_date": "2023/06"},
        )
        text = result.messages[0].content.text
        assert "2023/01" in text
        assert "2023/06" in text


class TestExecutiveReportPrompt:
    async def test_prompt_registered(self, mcp: FastMCP) -> None:
        from prompts.executive_report import register_prompts
        register_prompts(mcp)

        prompts = await mcp.list_prompts()
        names = [p.name for p in prompts]
        assert "executive_energy_report" in names

    async def test_prompt_contains_year(self, mcp: FastMCP) -> None:
        from prompts.executive_report import register_prompts
        register_prompts(mcp)

        result = await mcp.render_prompt(
            "executive_energy_report", {"cups": "ES001", "year": "2023"}
        )
        text = result.messages[0].content.text
        assert "2023" in text
        assert "executive_energy_report" in text

    async def test_prompt_mentions_report_sections(self, mcp: FastMCP) -> None:
        from prompts.executive_report import register_prompts
        register_prompts(mcp)

        result = await mcp.render_prompt(
            "executive_energy_report", {"cups": "ES001", "year": "2024"}
        )
        text = result.messages[0].content.text
        assert "Recommendations" in text or "recommendations" in text.lower()


class TestCompareYearsPrompt:
    async def test_prompt_registered(self, mcp: FastMCP) -> None:
        from prompts.compare_years import register_prompts
        register_prompts(mcp)

        prompts = await mcp.list_prompts()
        names = [p.name for p in prompts]
        assert "compare_years" in names

    async def test_prompt_contains_both_years(self, mcp: FastMCP) -> None:
        from prompts.compare_years import register_prompts
        register_prompts(mcp)

        result = await mcp.render_prompt(
            "compare_years",
            {
                "cups": "ES001",
                "distributor_code": "0023",
                "current_year": "2025",
                "previous_year": "2024",
            },
        )
        text = result.messages[0].content.text
        assert "2025" in text
        assert "2024" in text
        assert "compare_periods" in text
