"""Prompts package — MCP prompt registration."""
from __future__ import annotations

from fastmcp import FastMCP


def register_all_prompts(mcp: FastMCP) -> None:
    """Register every MCP prompt on the given FastMCP instance."""
    from prompts import analyse_supply, compare_years, executive_report

    analyse_supply.register_prompts(mcp)
    executive_report.register_prompts(mcp)
    compare_years.register_prompts(mcp)


__all__ = ["register_all_prompts"]
