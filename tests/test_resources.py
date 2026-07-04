"""Tests for resources/ package."""
from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastmcp import FastMCP

from auth import AuthManager
from cache import CacheManager
from config import Settings
from exceptions import DatadisAuthError
from models.distributors import DistributorExistence, DistributorsResponse
from models.groups import Group
from services.energy_service import EnergyService


@pytest.fixture
def mcp() -> FastMCP:
    return FastMCP("test")


@pytest.fixture
def mock_cache(test_settings: Settings) -> CacheManager:  # disabled
    return CacheManager(test_settings)


@pytest.fixture
def mock_auth() -> MagicMock:
    auth = MagicMock(spec=AuthManager)
    auth.is_authenticated = True
    return auth


@pytest.fixture
def mock_energy() -> AsyncMock:
    svc = AsyncMock(spec=EnergyService)
    svc.get_distributors.return_value = DistributorsResponse(
        dist_existence_user=DistributorExistence(distributor_codes=["0023", "0024"])
    )
    svc.get_groups.return_value = [
        Group(name="Home", description="Residential"),
        Group(name="Office", description="Commercial"),
    ]
    return svc


class TestStatusResource:
    async def test_returns_json_with_expected_keys(
        self, mcp: FastMCP, mock_cache: CacheManager, mock_auth: MagicMock
    ) -> None:
        from resources.status import register_resources
        register_resources(mcp, mock_cache, mock_auth)

        result = await mcp.read_resource("datadis://status")
        text = result.contents[0].content
        data = json.loads(text)
        assert "authenticated" in data
        assert "cache_enabled" in data
        assert "cache_stats" in data
        assert "version" in data

    async def test_reflects_auth_status_true(
        self, mcp: FastMCP, mock_cache: CacheManager, mock_auth: MagicMock
    ) -> None:
        mock_auth.is_authenticated = True
        from resources.status import register_resources
        register_resources(mcp, mock_cache, mock_auth)

        result = await mcp.read_resource("datadis://status")
        data = json.loads(result.contents[0].content)
        assert data["authenticated"] is True

    async def test_reflects_cache_disabled(
        self, mcp: FastMCP, mock_cache: CacheManager, mock_auth: MagicMock
    ) -> None:
        from resources.status import register_resources
        register_resources(mcp, mock_cache, mock_auth)

        result = await mcp.read_resource("datadis://status")
        data = json.loads(result.contents[0].content)
        assert data["cache_enabled"] is False  # test_settings has cache disabled


class TestDistributorsResource:
    async def test_returns_distributor_codes(
        self, mcp: FastMCP, mock_energy: AsyncMock
    ) -> None:
        from resources.distributors import register_resources
        register_resources(mcp, mock_energy)

        result = await mcp.read_resource("datadis://distributors")
        data = json.loads(result.contents[0].content)
        assert "distributor_codes" in data
        assert "0023" in data["distributor_codes"]
        assert data["count"] == 2

    async def test_returns_error_json_on_api_failure(
        self, mcp: FastMCP, mock_energy: AsyncMock
    ) -> None:
        mock_energy.get_distributors.side_effect = DatadisAuthError()
        from resources.distributors import register_resources
        register_resources(mcp, mock_energy)

        result = await mcp.read_resource("datadis://distributors")
        data = json.loads(result.contents[0].content)
        assert "error" in data
        assert data["error_code"] == "401"


class TestGroupsResource:
    async def test_returns_groups(
        self, mcp: FastMCP, mock_energy: AsyncMock
    ) -> None:
        from resources.groups import register_resources
        register_resources(mcp, mock_energy)

        result = await mcp.read_resource("datadis://groups")
        data = json.loads(result.contents[0].content)
        assert data["count"] == 2
        assert data["groups"][0]["name"] == "Home"

    async def test_returns_error_json_on_api_failure(
        self, mcp: FastMCP, mock_energy: AsyncMock
    ) -> None:
        mock_energy.get_groups.side_effect = DatadisAuthError()
        from resources.groups import register_resources
        register_resources(mcp, mock_energy)

        result = await mcp.read_resource("datadis://groups")
        data = json.loads(result.contents[0].content)
        assert "error" in data
