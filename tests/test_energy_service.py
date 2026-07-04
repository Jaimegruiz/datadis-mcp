"""Tests for services/energy_service.py."""
from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from cache import (
    NS_SUPPLIES,
    CacheManager,
)
from config import Settings
from models.consumption import ConsumptionResponse
from models.contract import ContractResponse
from models.distributors import DistributorsResponse
from models.groups import Group
from models.max_power import MaxPowerResponse
from models.reactive import ReactiveResponse
from models.supply import SuppliesResponse
from services.energy_service import EnergyService


@pytest.fixture
def mock_client() -> AsyncMock:
    """Return a mocked DatadisClient."""
    client = AsyncMock()
    client.get_supplies_v2.return_value = SuppliesResponse.model_validate(
        {"supplies": [], "distributorError": []}
    )
    client.get_contract_detail_v2.return_value = ContractResponse.model_validate(
        {"contract": [], "distributorError": []}
    )
    client.get_consumption_data_v2.return_value = ConsumptionResponse.model_validate(
        {"timeCurve": [], "distributorError": []}
    )
    client.get_max_power_v2.return_value = MaxPowerResponse.model_validate(
        {"maxPower": [], "distributorError": []}
    )
    client.get_reactive_data_v2.return_value = ReactiveResponse.model_validate(
        {"reactiveEnergy": None, "distributorError": []}
    )
    client.get_distributors_with_supplies_v2.return_value = DistributorsResponse.model_validate(
        {"distExistenceUser": {"distributorCodes": ["0023"]}, "distributorError": []}
    )
    client.get_groups_v2.return_value = [Group(name="Home", description="Residential")]
    return client


@pytest.fixture
def disabled_cache(test_settings: Settings) -> CacheManager:
    return CacheManager(test_settings)  # cache_enabled=False by default in test_settings


@pytest.fixture
def service(mock_client: AsyncMock, disabled_cache: CacheManager) -> EnergyService:
    return EnergyService(mock_client, disabled_cache)


class TestGetSupplies:
    async def test_calls_client_on_cache_miss(
        self, service: EnergyService, mock_client: AsyncMock
    ) -> None:
        result = await service.get_supplies()
        mock_client.get_supplies_v2.assert_awaited_once()
        assert isinstance(result, SuppliesResponse)

    async def test_passes_authorized_nif(
        self, service: EnergyService, mock_client: AsyncMock
    ) -> None:
        await service.get_supplies(authorized_nif="12345678A")
        mock_client.get_supplies_v2.assert_awaited_once_with(
            authorized_nif="12345678A", distributor_code=None
        )

    async def test_returns_cached_value(self, mock_client: AsyncMock, test_settings: Settings) -> None:
        """When cache is enabled and warm, the client should NOT be called."""
        from config import Settings

        cached_response = SuppliesResponse.model_validate({"supplies": [], "distributorError": []})
        enabled_settings = Settings(
            datadis_username="u",
            datadis_password="p",  # type: ignore[arg-type]
            datadis_base_url="https://datadis.es",  # type: ignore[arg-type]
            cache_enabled=True,
        )
        cache = CacheManager(enabled_settings)
        await cache.set(NS_SUPPLIES, cached_response, authorized_nif=None, distributor_code=None)

        svc = EnergyService(mock_client, cache)
        result = await svc.get_supplies()

        mock_client.get_supplies_v2.assert_not_awaited()
        assert result is cached_response


class TestGetContract:
    async def test_calls_client_with_correct_params(
        self, service: EnergyService, mock_client: AsyncMock
    ) -> None:
        await service.get_contract(cups="ES001", distributor_code="0023")
        mock_client.get_contract_detail_v2.assert_awaited_once_with(
            cups="ES001",
            distributor_code="0023",
            authorized_nif=None,
        )

    async def test_returns_contract_response(
        self, service: EnergyService
    ) -> None:
        result = await service.get_contract(cups="ES001", distributor_code="0023")
        assert isinstance(result, ContractResponse)


class TestGetConsumption:
    async def test_calls_client_with_all_params(
        self, service: EnergyService, mock_client: AsyncMock
    ) -> None:
        await service.get_consumption(
            cups="ES001",
            distributor_code="0023",
            start_date="2024/01",
            end_date="2024/12",
            measurement_type=0,
            point_type=5,
        )
        mock_client.get_consumption_data_v2.assert_awaited_once_with(
            cups="ES001",
            distributor_code="0023",
            start_date="2024/01",
            end_date="2024/12",
            measurement_type=0,
            point_type=5,
            authorized_nif=None,
        )

    async def test_returns_consumption_response(
        self, service: EnergyService
    ) -> None:
        result = await service.get_consumption(
            cups="ES001",
            distributor_code="0023",
            start_date="2024/01",
            end_date="2024/12",
            measurement_type=0,
            point_type=5,
        )
        assert isinstance(result, ConsumptionResponse)


class TestGetMaxPower:
    async def test_calls_client(self, service: EnergyService, mock_client: AsyncMock) -> None:
        await service.get_max_power(
            cups="ES001",
            distributor_code="0023",
            start_date="2024/01",
            end_date="2024/12",
        )
        mock_client.get_max_power_v2.assert_awaited_once()

    async def test_returns_max_power_response(self, service: EnergyService) -> None:
        result = await service.get_max_power(
            cups="ES001", distributor_code="0023",
            start_date="2024/01", end_date="2024/12",
        )
        assert isinstance(result, MaxPowerResponse)


class TestGetReactiveEnergy:
    async def test_calls_client(self, service: EnergyService, mock_client: AsyncMock) -> None:
        await service.get_reactive_energy(
            cups="ES001", distributor_code="0023",
            start_date="2024/01", end_date="2024/12",
        )
        mock_client.get_reactive_data_v2.assert_awaited_once()

    async def test_returns_reactive_response(self, service: EnergyService) -> None:
        result = await service.get_reactive_energy(
            cups="ES001", distributor_code="0023",
            start_date="2024/01", end_date="2024/12",
        )
        assert isinstance(result, ReactiveResponse)


class TestGetDistributors:
    async def test_calls_client(self, service: EnergyService, mock_client: AsyncMock) -> None:
        await service.get_distributors()
        mock_client.get_distributors_with_supplies_v2.assert_awaited_once_with(
            authorized_nif=None
        )

    async def test_returns_distributor_codes(self, service: EnergyService) -> None:
        result = await service.get_distributors()
        assert isinstance(result, DistributorsResponse)
        assert "0023" in result.codes


class TestGetGroups:
    async def test_calls_client_with_no_params(
        self, service: EnergyService, mock_client: AsyncMock
    ) -> None:
        await service.get_groups()
        mock_client.get_groups_v2.assert_awaited_once_with()

    async def test_returns_list_of_groups(self, service: EnergyService) -> None:
        result = await service.get_groups()
        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0].name == "Home"
