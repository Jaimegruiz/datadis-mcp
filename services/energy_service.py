"""EnergyService — thin cache-aware wrapper around DatadisClient.

Design decisions
----------------
* Cache-aside pattern: check cache first, call API on miss, write-through on success.
* Cache keys are built from method kwargs; must match exactly on get and set.
* Exceptions from the client propagate unchanged — the tool layer formats them.
* ``get_groups`` has no parameters because the underlying API endpoint does not
  accept any query parameters (confirmed in datadis_client.py).
"""
from __future__ import annotations

from typing import cast

import structlog

from cache import CacheManager
from cache.cache_manager import (
    NS_CONSUMPTION,
    NS_CONTRACTS,
    NS_DISTRIBUTORS,
    NS_GROUPS,
    NS_MAX_POWER,
    NS_REACTIVE,
    NS_SUPPLIES,
)
from datadis_client import DatadisClient
from models.consumption import ConsumptionResponse
from models.contract import ContractResponse
from models.distributors import DistributorsResponse
from models.groups import Group
from models.max_power import MaxPowerResponse
from models.reactive import ReactiveResponse
from models.supply import SuppliesResponse

logger = structlog.get_logger(__name__)


class EnergyService:
    """Cache-aware wrapper around DatadisClient.

    Usage::

        service = EnergyService(client, cache)
        supplies = await service.get_supplies()
    """

    def __init__(self, client: DatadisClient, cache: CacheManager) -> None:
        self._client = client
        self._cache = cache
        self._log = logger.bind(component="energy_service")

    # ── Supplies ──────────────────────────────────────────────────────────────

    async def get_supplies(
        self,
        authorized_nif: str | None = None,
        distributor_code: str | None = None,
    ) -> SuppliesResponse:
        cached = await self._cache.get(
            NS_SUPPLIES,
            authorized_nif=authorized_nif,
            distributor_code=distributor_code,
        )
        if cached is not None:
            self._log.debug("cache_hit", namespace=NS_SUPPLIES)
            return cast(SuppliesResponse, cached)

        result = await self._client.get_supplies_v2(
            authorized_nif=authorized_nif,
            distributor_code=distributor_code,
        )
        await self._cache.set(
            NS_SUPPLIES,
            result,
            authorized_nif=authorized_nif,
            distributor_code=distributor_code,
        )
        return result

    # ── Contract ──────────────────────────────────────────────────────────────

    async def get_contract(
        self,
        cups: str,
        distributor_code: str,
        authorized_nif: str | None = None,
    ) -> ContractResponse:
        cached = await self._cache.get(
            NS_CONTRACTS,
            cups=cups,
            distributor_code=distributor_code,
            authorized_nif=authorized_nif,
        )
        if cached is not None:
            self._log.debug("cache_hit", namespace=NS_CONTRACTS, cups=cups)
            return cast(ContractResponse, cached)

        result = await self._client.get_contract_detail_v2(
            cups=cups,
            distributor_code=distributor_code,
            authorized_nif=authorized_nif,
        )
        await self._cache.set(
            NS_CONTRACTS,
            result,
            cups=cups,
            distributor_code=distributor_code,
            authorized_nif=authorized_nif,
        )
        return result

    # ── Consumption ───────────────────────────────────────────────────────────

    async def get_consumption(
        self,
        cups: str,
        distributor_code: str,
        start_date: str,
        end_date: str,
        measurement_type: int,
        point_type: int,
        authorized_nif: str | None = None,
    ) -> ConsumptionResponse:
        cached = await self._cache.get(
            NS_CONSUMPTION,
            cups=cups,
            distributor_code=distributor_code,
            start_date=start_date,
            end_date=end_date,
            measurement_type=measurement_type,
            point_type=point_type,
            authorized_nif=authorized_nif,
        )
        if cached is not None:
            self._log.debug("cache_hit", namespace=NS_CONSUMPTION, cups=cups)
            return cast(ConsumptionResponse, cached)

        result = await self._client.get_consumption_data_v2(
            cups=cups,
            distributor_code=distributor_code,
            start_date=start_date,
            end_date=end_date,
            measurement_type=measurement_type,
            point_type=point_type,
            authorized_nif=authorized_nif,
        )
        await self._cache.set(
            NS_CONSUMPTION,
            result,
            cups=cups,
            distributor_code=distributor_code,
            start_date=start_date,
            end_date=end_date,
            measurement_type=measurement_type,
            point_type=point_type,
            authorized_nif=authorized_nif,
        )
        return result

    # ── Max Power ─────────────────────────────────────────────────────────────

    async def get_max_power(
        self,
        cups: str,
        distributor_code: str,
        start_date: str,
        end_date: str,
        authorized_nif: str | None = None,
    ) -> MaxPowerResponse:
        cached = await self._cache.get(
            NS_MAX_POWER,
            cups=cups,
            distributor_code=distributor_code,
            start_date=start_date,
            end_date=end_date,
            authorized_nif=authorized_nif,
        )
        if cached is not None:
            self._log.debug("cache_hit", namespace=NS_MAX_POWER, cups=cups)
            return cast(MaxPowerResponse, cached)

        result = await self._client.get_max_power_v2(
            cups=cups,
            distributor_code=distributor_code,
            start_date=start_date,
            end_date=end_date,
            authorized_nif=authorized_nif,
        )
        await self._cache.set(
            NS_MAX_POWER,
            result,
            cups=cups,
            distributor_code=distributor_code,
            start_date=start_date,
            end_date=end_date,
            authorized_nif=authorized_nif,
        )
        return result

    # ── Reactive Energy ───────────────────────────────────────────────────────

    async def get_reactive_energy(
        self,
        cups: str,
        distributor_code: str,
        start_date: str,
        end_date: str,
        authorized_nif: str | None = None,
    ) -> ReactiveResponse:
        cached = await self._cache.get(
            NS_REACTIVE,
            cups=cups,
            distributor_code=distributor_code,
            start_date=start_date,
            end_date=end_date,
            authorized_nif=authorized_nif,
        )
        if cached is not None:
            self._log.debug("cache_hit", namespace=NS_REACTIVE, cups=cups)
            return cast(ReactiveResponse, cached)

        result = await self._client.get_reactive_data_v2(
            cups=cups,
            distributor_code=distributor_code,
            start_date=start_date,
            end_date=end_date,
            authorized_nif=authorized_nif,
        )
        await self._cache.set(
            NS_REACTIVE,
            result,
            cups=cups,
            distributor_code=distributor_code,
            start_date=start_date,
            end_date=end_date,
            authorized_nif=authorized_nif,
        )
        return result

    # ── Distributors ──────────────────────────────────────────────────────────

    async def get_distributors(
        self,
        authorized_nif: str | None = None,
    ) -> DistributorsResponse:
        cached = await self._cache.get(NS_DISTRIBUTORS, authorized_nif=authorized_nif)
        if cached is not None:
            self._log.debug("cache_hit", namespace=NS_DISTRIBUTORS)
            return cast(DistributorsResponse, cached)

        result = await self._client.get_distributors_with_supplies_v2(
            authorized_nif=authorized_nif,
        )
        await self._cache.set(NS_DISTRIBUTORS, result, authorized_nif=authorized_nif)
        return result

    # ── Groups ────────────────────────────────────────────────────────────────

    async def get_groups(self) -> list[Group]:
        """Get supply groups.

        The underlying API endpoint accepts no query parameters; the cache key
        is therefore constant (empty kwargs dict).
        """
        cached = await self._cache.get(NS_GROUPS)
        if cached is not None:
            self._log.debug("cache_hit", namespace=NS_GROUPS)
            return cast(list[Group], cached)

        result = await self._client.get_groups_v2()
        await self._cache.set(NS_GROUPS, result)
        return result
