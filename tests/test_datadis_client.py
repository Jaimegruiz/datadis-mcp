"""Tests for datadis_client.py — HTTP client against mocked Datadis API."""
from __future__ import annotations

import httpx
import pytest
import respx

from auth import AuthManager
from config import Settings
from datadis_client import (
    _EP_CONSUMPTION,
    _EP_CONTRACT,
    _EP_DISTRIBUTORS,
    _EP_GROUPS,
    _EP_MAX_POWER,
    _EP_REACTIVE,
    _EP_SUPPLIES,
    DatadisClient,
)
from exceptions import (
    DatadisForbiddenError,
    DatadisNotFoundError,
    DatadisRateLimitError,
    DatadisServerError,
    DatadisValidationError,
)
from models import (
    ConsumptionResponse,
    ContractResponse,
    DistributorsResponse,
    Group,
    MaxPowerResponse,
    ReactiveResponse,
    SuppliesResponse,
)

BASE = "https://test.datadis.es"
FAKE_TOKEN = "test.bearer.token"

# ── Sample API response fixtures ──────────────────────────────────────────────

SUPPLIES_PAYLOAD = {
    "supplies": [
        {
            "cups": "ES0021000000000000AA",
            "address": "Calle Mayor 1",
            "postalCode": "28001",
            "province": "Madrid",
            "municipality": "Madrid",
            "distributor": "Iberdrola",
            "distributorCode": "0021",
            "pointType": 5,
            "validDateFrom": "2020/01",
            "validDateTo": None,
        }
    ],
    "distributorError": [],
}

CONTRACT_PAYLOAD = {
    "contract": [
        {
            "cups": "ES0021000000000000AA",
            "distributor": "Iberdrola",
            "marketer": "Holaluz",
            "accessFare": "2.0TD",
            "contractedPowerkW": [3.45, 3.45],
            "startDate": "2020/01/01",
        }
    ],
    "distributorError": [],
}

CONSUMPTION_PAYLOAD = {
    "timeCurve": [
        {
            "date": "2024/01/01",
            "time": "01:00",
            "consumptionKWh": 0.250,
            "obtainMethod": "R",
        }
    ],
    "distributorError": [],
}

MAX_POWER_PAYLOAD = {
    "maxPower": [
        {
            "date": "2024/01/01",
            "time": "12:00",
            "maxPower": 3.2,
            "period": "P1",
        }
    ],
    "distributorError": [],
}

DISTRIBUTORS_PAYLOAD = {
    "distExistenceUser": {"distributorCodes": ["0021", "0031"]},
    "distributorError": [],
}

REACTIVE_PAYLOAD = {
    "reactiveEnergy": {
        "cups": "ES0021000000000000AA",
        "energy": [
            {
                "date": "2024/01/01",
                "energy_p1": 10.5,
                "energy_p2": 5.3,
            }
        ],
        "code": "00",
        "code_desc": "OK",
    },
    "distributorError": [],
}

GROUPS_PAYLOAD = [
    {"name": "Group A", "description": "Test group"},
]


# ── Helpers ───────────────────────────────────────────────────────────────────

async def _make_authed_client(
    settings: Settings,
) -> tuple[DatadisClient, AuthManager]:
    auth = AuthManager(settings)
    # Pre-inject a valid token so tests don't need to mock the login endpoint
    auth._token = FAKE_TOKEN
    auth._acquired_at = 1e18   # far future monotonic — never expires
    return DatadisClient(settings, auth), auth


# ── Tests ─────────────────────────────────────────────────────────────────────

class TestGetSuppliesV2:
    @respx.mock
    async def test_returns_supplies_response(self, test_settings: Settings) -> None:
        respx.get(f"{BASE}{_EP_SUPPLIES}").mock(
            return_value=httpx.Response(200, json=SUPPLIES_PAYLOAD)
        )
        client, _ = await _make_authed_client(test_settings)
        async with client:
            result = await client.get_supplies_v2()

        assert isinstance(result, SuppliesResponse)
        assert len(result.supplies) == 1
        assert result.supplies[0].cups == "ES0021000000000000AA"
        assert result.supplies[0].distributor_code == "0021"

    @respx.mock
    async def test_passes_authorized_nif_as_query_param(
        self, test_settings: Settings
    ) -> None:
        route = respx.get(f"{BASE}{_EP_SUPPLIES}").mock(
            return_value=httpx.Response(200, json=SUPPLIES_PAYLOAD)
        )
        client, _ = await _make_authed_client(test_settings)
        async with client:
            await client.get_supplies_v2(authorized_nif="87654321B")

        assert "authorizedNif=87654321B" in str(route.calls.last.request.url)

    @respx.mock
    async def test_none_authorized_nif_not_in_params(
        self, test_settings: Settings
    ) -> None:
        route = respx.get(f"{BASE}{_EP_SUPPLIES}").mock(
            return_value=httpx.Response(200, json=SUPPLIES_PAYLOAD)
        )
        client, _ = await _make_authed_client(test_settings)
        async with client:
            await client.get_supplies_v2(authorized_nif=None)

        assert "authorizedNif" not in str(route.calls.last.request.url)


class TestGetContractDetailV2:
    @respx.mock
    async def test_returns_contract_response(self, test_settings: Settings) -> None:
        respx.get(f"{BASE}{_EP_CONTRACT}").mock(
            return_value=httpx.Response(200, json=CONTRACT_PAYLOAD)
        )
        client, _ = await _make_authed_client(test_settings)
        async with client:
            result = await client.get_contract_detail_v2(
                cups="ES0021000000000000AA",
                distributor_code="0021",
            )

        assert isinstance(result, ContractResponse)
        assert result.first is not None
        assert result.first.marketer == "Holaluz"
        assert result.first.contracted_power_kw == [3.45, 3.45]


class TestGetConsumptionDataV2:
    @respx.mock
    async def test_returns_consumption_response(self, test_settings: Settings) -> None:
        respx.get(f"{BASE}{_EP_CONSUMPTION}").mock(
            return_value=httpx.Response(200, json=CONSUMPTION_PAYLOAD)
        )
        client, _ = await _make_authed_client(test_settings)
        async with client:
            result = await client.get_consumption_data_v2(
                cups="ES0021000000000000AA",
                distributor_code="0021",
                start_date="2024/01",
                end_date="2024/01",
                measurement_type=0,
                point_type=5,
            )

        assert isinstance(result, ConsumptionResponse)
        assert result.record_count == 1
        assert result.total_kwh == pytest.approx(0.250)


class TestGetMaxPowerV2:
    @respx.mock
    async def test_returns_max_power_response(self, test_settings: Settings) -> None:
        respx.get(f"{BASE}{_EP_MAX_POWER}").mock(
            return_value=httpx.Response(200, json=MAX_POWER_PAYLOAD)
        )
        client, _ = await _make_authed_client(test_settings)
        async with client:
            result = await client.get_max_power_v2(
                cups="ES0021000000000000AA",
                distributor_code="0021",
                start_date="2024/01",
                end_date="2024/01",
            )

        assert isinstance(result, MaxPowerResponse)
        assert result.peak_power == pytest.approx(3.2)


class TestGetDistributorsV2:
    @respx.mock
    async def test_returns_distributors_response(self, test_settings: Settings) -> None:
        respx.get(f"{BASE}{_EP_DISTRIBUTORS}").mock(
            return_value=httpx.Response(200, json=DISTRIBUTORS_PAYLOAD)
        )
        client, _ = await _make_authed_client(test_settings)
        async with client:
            result = await client.get_distributors_with_supplies_v2()

        assert isinstance(result, DistributorsResponse)
        assert result.codes == ["0021", "0031"]


class TestGetReactiveDataV2:
    @respx.mock
    async def test_returns_reactive_response(self, test_settings: Settings) -> None:
        respx.get(f"{BASE}{_EP_REACTIVE}").mock(
            return_value=httpx.Response(200, json=REACTIVE_PAYLOAD)
        )
        client, _ = await _make_authed_client(test_settings)
        async with client:
            result = await client.get_reactive_data_v2(
                cups="ES0021000000000000AA",
                distributor_code="0021",
                start_date="2024/01",
                end_date="2024/01",
            )

        assert isinstance(result, ReactiveResponse)
        assert result.reactive_energy is not None
        assert result.reactive_energy.total_kwh == pytest.approx(15.8)


class TestGetGroupsV2:
    @respx.mock
    async def test_returns_list_of_groups(self, test_settings: Settings) -> None:
        respx.get(f"{BASE}{_EP_GROUPS}").mock(
            return_value=httpx.Response(200, json=GROUPS_PAYLOAD)
        )
        client, _ = await _make_authed_client(test_settings)
        async with client:
            result = await client.get_groups_v2()

        assert isinstance(result, list)
        assert len(result) == 1
        assert isinstance(result[0], Group)
        assert result[0].name == "Group A"

    @respx.mock
    async def test_returns_empty_list_on_non_list_response(
        self, test_settings: Settings
    ) -> None:
        respx.get(f"{BASE}{_EP_GROUPS}").mock(
            return_value=httpx.Response(200, json={})
        )
        client, _ = await _make_authed_client(test_settings)
        async with client:
            result = await client.get_groups_v2()

        assert result == []


class TestErrorHandling:
    @respx.mock
    async def test_400_raises_validation_error(self, test_settings: Settings) -> None:
        respx.get(f"{BASE}{_EP_SUPPLIES}").mock(
            return_value=httpx.Response(400, text="Bad Request")
        )
        client, _ = await _make_authed_client(test_settings)
        async with client:
            with pytest.raises(DatadisValidationError):
                await client.get_supplies_v2()

    @respx.mock
    async def test_403_raises_forbidden_error(self, test_settings: Settings) -> None:
        respx.get(f"{BASE}{_EP_SUPPLIES}").mock(
            return_value=httpx.Response(403)
        )
        client, _ = await _make_authed_client(test_settings)
        async with client:
            with pytest.raises(DatadisForbiddenError):
                await client.get_supplies_v2()

    @respx.mock
    async def test_404_raises_not_found_error(self, test_settings: Settings) -> None:
        respx.get(f"{BASE}{_EP_SUPPLIES}").mock(
            return_value=httpx.Response(404)
        )
        client, _ = await _make_authed_client(test_settings)
        async with client:
            with pytest.raises(DatadisNotFoundError):
                await client.get_supplies_v2()

    @respx.mock
    async def test_429_raises_rate_limit_error(self, test_settings: Settings) -> None:
        respx.get(f"{BASE}{_EP_SUPPLIES}").mock(
            return_value=httpx.Response(429, headers={"Retry-After": "30"})
        )
        client, _ = await _make_authed_client(test_settings)
        async with client:
            with pytest.raises(DatadisRateLimitError) as exc_info:
                await client.get_supplies_v2()
        assert exc_info.value.retry_after == 30

    @respx.mock
    async def test_500_raises_server_error(self, test_settings: Settings) -> None:
        respx.get(f"{BASE}{_EP_SUPPLIES}").mock(
            return_value=httpx.Response(500)
        )
        client, _ = await _make_authed_client(test_settings)
        # http_max_retries=1 in test_settings → only 1 attempt
        async with client:
            with pytest.raises(DatadisServerError):
                await client.get_supplies_v2()

    @respx.mock
    async def test_401_invalidates_token_and_retries(
        self, test_settings: Settings
    ) -> None:
        """On 401, the client should invalidate the token and retry once."""
        route = respx.get(f"{BASE}{_EP_SUPPLIES}").mock(
            side_effect=[
                httpx.Response(401),                           # first: expired token
                httpx.Response(200, json=SUPPLIES_PAYLOAD),   # second: fresh token
            ]
        )
        # Mock login for the re-authentication
        login_route = respx.post(
            f"{BASE}/nikola-auth/tokens/login"
        ).mock(return_value=httpx.Response(200, text="new.valid.token"))

        auth = AuthManager(test_settings)
        # Start authenticated
        auth._token = "expired.token"
        auth._acquired_at = 1e18

        client = DatadisClient(test_settings, auth)
        async with client:
            result = await client.get_supplies_v2()

        assert route.call_count == 2
        assert login_route.call_count == 1
        assert isinstance(result, SuppliesResponse)

    async def test_used_without_context_manager_raises(
        self, test_settings: Settings
    ) -> None:
        auth = AuthManager(test_settings)
        client = DatadisClient(test_settings, auth)
        with pytest.raises(RuntimeError, match="context manager"):
            await client.get_supplies_v2()
