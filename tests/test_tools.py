"""Tests for MCP tools (tools/ package).

Uses mcp.call_tool() - the public FastMCP 3.x API - so tests exercise
the same path a real MCP client would use.
"""
from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from fastmcp import FastMCP

from exceptions import DatadisAuthError, DatadisNotFoundError
from models.consumption import ConsumptionResponse
from models.contract import Contract, ContractResponse
from models.distributors import DistributorExistence, DistributorsResponse
from models.groups import Group
from models.max_power import MaxPowerResponse
from models.reactive import ReactiveResponse
from models.supply import SuppliesResponse, Supply
from services.analysis_service import AnalysisService
from services.energy_service import EnergyService

_CUPS = "ES0021000123456789AB"
_DIST = "0023"


def _make_energy_service() -> AsyncMock:
    svc = AsyncMock(spec=EnergyService)
    svc.get_supplies.return_value = SuppliesResponse(
        supplies=[
            Supply.model_validate({
                "cups": _CUPS, "address": "Calle Mayor 1",
                "distributorCode": _DIST, "distributor": "ENDESA",
                "postalCode": "28001", "province": "Madrid",
                "municipality": "Madrid", "pointType": 5,
            })
        ]
    )
    svc.get_contract.return_value = ContractResponse(
        contract=[Contract.model_validate({
            "cups": _CUPS, "distributor": "ENDESA",
            "marketer": "Test", "contractedPowerkW": [4.6],
        })]
    )
    svc.get_consumption.return_value = ConsumptionResponse(time_curve=[])
    svc.get_max_power.return_value = MaxPowerResponse(max_power=[])
    svc.get_reactive_energy.return_value = ReactiveResponse(reactive_energy=None)
    svc.get_distributors.return_value = DistributorsResponse(
        dist_existence_user=DistributorExistence(distributor_codes=[_DIST])
    )
    svc.get_groups.return_value = [Group(name="Home", description="Residential")]
    return svc


def _make_analysis_service() -> AsyncMock:
    svc = AsyncMock(spec=AnalysisService)
    svc.get_supply_overview.return_value = {
        "cups": _CUPS, "distributor_code": _DIST, "contract": {"marketer": "Test"},
    }
    svc.get_energy_profile.return_value = {"cups": _CUPS, "total_kwh": 500.0}
    svc.compare_periods.return_value = {"cups": _CUPS, "delta_kwh": 50.0}
    svc.detect_anomalies.return_value = {"cups": _CUPS, "anomaly_count": 1}
    svc.get_self_consumption_analysis.return_value = {"cups": _CUPS, "has_self_consumption_data": False}
    svc.executive_energy_report.return_value = {"cups": _CUPS, "year": "2024", "recommendations": []}
    return svc


@pytest.fixture
def energy_svc() -> AsyncMock:
    return _make_energy_service()


@pytest.fixture
def analysis_svc() -> AsyncMock:
    return _make_analysis_service()


class TestGetSuppliesTool:
    async def test_success_response_structure(self, energy_svc: AsyncMock) -> None:
        mcp = FastMCP("test")
        from tools.supplies import register_tools
        register_tools(mcp, energy_svc)
        result = await mcp.call_tool("get_supplies", {})
        data = result.structured_content
        assert data["success"] is True
        assert "supplies" in data
        assert data["count"] == 1

    async def test_error_on_auth_failure(self, energy_svc: AsyncMock) -> None:
        energy_svc.get_supplies.side_effect = DatadisAuthError()
        mcp = FastMCP("test")
        from tools.supplies import register_tools
        register_tools(mcp, energy_svc)
        result = await mcp.call_tool("get_supplies", {})
        data = result.structured_content
        assert data["success"] is False
        assert data["error_code"] == "401"


class TestGetContractTool:
    async def test_success_returns_contracts(self, energy_svc: AsyncMock) -> None:
        mcp = FastMCP("test")
        from tools.contracts import register_tools
        register_tools(mcp, energy_svc)
        result = await mcp.call_tool("get_contract", {"cups": _CUPS, "distributor_code": _DIST})
        data = result.structured_content
        assert data["success"] is True
        assert len(data["contracts"]) == 1

    async def test_error_on_not_found(self, energy_svc: AsyncMock) -> None:
        energy_svc.get_contract.side_effect = DatadisNotFoundError()
        mcp = FastMCP("test")
        from tools.contracts import register_tools
        register_tools(mcp, energy_svc)
        result = await mcp.call_tool("get_contract", {"cups": _CUPS, "distributor_code": _DIST})
        data = result.structured_content
        assert data["success"] is False
        assert data["error_code"] == "404"


class TestGetConsumptionTool:
    async def test_success(self, energy_svc: AsyncMock) -> None:
        mcp = FastMCP("test")
        from tools.consumption import register_tools
        register_tools(mcp, energy_svc)
        result = await mcp.call_tool(
            "get_consumption",
            {"cups": _CUPS, "distributor_code": _DIST, "start_date": "2024/01", "end_date": "2024/12"},
        )
        data = result.structured_content
        assert data["success"] is True
        assert "total_kwh" in data
        assert "time_curve" in data


class TestGetMaxPowerTool:
    async def test_success(self, energy_svc: AsyncMock) -> None:
        mcp = FastMCP("test")
        from tools.max_power import register_tools
        register_tools(mcp, energy_svc)
        result = await mcp.call_tool(
            "get_max_power",
            {"cups": _CUPS, "distributor_code": _DIST, "start_date": "2024/01", "end_date": "2024/12"},
        )
        data = result.structured_content
        assert data["success"] is True
        assert "peak_power_kw" in data


class TestGetReactiveEnergyTool:
    async def test_success(self, energy_svc: AsyncMock) -> None:
        mcp = FastMCP("test")
        from tools.reactive import register_tools
        register_tools(mcp, energy_svc)
        result = await mcp.call_tool(
            "get_reactive_energy",
            {"cups": _CUPS, "distributor_code": _DIST, "start_date": "2024/01", "end_date": "2024/12"},
        )
        data = result.structured_content
        assert data["success"] is True
        assert data["reactive_energy"] is None


class TestGetDistributorsTool:
    async def test_returns_codes(self, energy_svc: AsyncMock) -> None:
        mcp = FastMCP("test")
        from tools.distributors import register_tools
        register_tools(mcp, energy_svc)
        result = await mcp.call_tool("get_distributors", {})
        data = result.structured_content
        assert data["success"] is True
        assert _DIST in data["distributor_codes"]


class TestGetGroupsTool:
    async def test_returns_groups(self, energy_svc: AsyncMock) -> None:
        mcp = FastMCP("test")
        from tools.groups import register_tools
        register_tools(mcp, energy_svc)
        result = await mcp.call_tool("get_groups", {})
        data = result.structured_content
        assert data["success"] is True
        assert data["count"] == 1
        assert data["groups"][0]["name"] == "Home"


class TestSemanticTools:
    async def test_get_supply_overview_success(self, analysis_svc: AsyncMock) -> None:
        mcp = FastMCP("test")
        from tools.semantic import register_tools
        register_tools(mcp, analysis_svc)
        result = await mcp.call_tool("get_supply_overview", {"cups": _CUPS})
        data = result.structured_content
        assert data["success"] is True
        assert data["data"]["cups"] == _CUPS

    async def test_get_energy_profile_success(self, analysis_svc: AsyncMock) -> None:
        mcp = FastMCP("test")
        from tools.semantic import register_tools
        register_tools(mcp, analysis_svc)
        result = await mcp.call_tool(
            "get_energy_profile",
            {"cups": _CUPS, "distributor_code": _DIST, "start_date": "2024/01", "end_date": "2024/12"},
        )
        data = result.structured_content
        assert data["success"] is True
        assert data["data"]["total_kwh"] == 500.0

    async def test_executive_report_success(self, analysis_svc: AsyncMock) -> None:
        mcp = FastMCP("test")
        from tools.semantic import register_tools
        register_tools(mcp, analysis_svc)
        result = await mcp.call_tool("executive_energy_report", {"cups": _CUPS, "year": "2024"})
        data = result.structured_content
        assert data["success"] is True
        assert data["data"]["year"] == "2024"

    async def test_error_propagated_as_failure(self, analysis_svc: AsyncMock) -> None:
        analysis_svc.get_supply_overview.side_effect = DatadisNotFoundError("CUPS not found")
        mcp = FastMCP("test")
        from tools.semantic import register_tools
        register_tools(mcp, analysis_svc)
        result = await mcp.call_tool("get_supply_overview", {"cups": "ES_MISSING"})
        data = result.structured_content
        assert data["success"] is False
        assert data["error_code"] == "404"
