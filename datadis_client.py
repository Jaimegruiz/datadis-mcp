"""Async HTTP client for Datadis API V2.

Design decisions
----------------
* All methods are coroutines — no blocking I/O anywhere.
* A single ``httpx.AsyncClient`` is reused across requests (connection pool).
* Must be used as an async context manager to ensure the underlying client
  is properly closed.
* ``_request`` handles auth injection, 401 retry (once), and delegates
  transient-error retries to ``tenacity``.
* Only V2 endpoints are implemented; V1 is intentionally omitted.
* ``params`` with ``None`` values are filtered before sending to avoid
  sending ``?authorizedNif=None`` in the query string.
* Request IDs are generated per-call for end-to-end log correlation.
"""
from __future__ import annotations

import time
import uuid
from typing import Any, Final

import httpx
import structlog
from tenacity import (
    AsyncRetrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from auth import AuthManager
from config import Settings
from exceptions import (
    DatadisAuthError,
    DatadisConnectionError,
    DatadisForbiddenError,
    DatadisNotFoundError,
    DatadisRateLimitError,
    DatadisServerError,
    DatadisTimeoutError,
    DatadisValidationError,
)
from models.consumption import ConsumptionResponse
from models.contract import ContractResponse
from models.distributors import DistributorsResponse
from models.groups import Group
from models.max_power import MaxPowerResponse
from models.reactive import ReactiveResponse
from models.supply import SuppliesResponse

logger = structlog.get_logger(__name__)

# ── Endpoint constants ────────────────────────────────────────────────────────
_EP_SUPPLIES: Final[str] = "/api-private/api/get-supplies-v2"
_EP_CONTRACT: Final[str] = "/api-private/api/get-contract-detail-v2"
_EP_CONSUMPTION: Final[str] = "/api-private/api/get-consumption-data-v2"
_EP_MAX_POWER: Final[str] = "/api-private/api/get-max-power-v2"
_EP_DISTRIBUTORS: Final[str] = "/api-private/api/get-distributors-with-supplies-v2"
_EP_REACTIVE: Final[str] = "/api-private/api/get-reactive-data-v2"
_EP_GROUPS: Final[str] = "/api-private/api/get-groups-v2"

# Exception types that trigger automatic retries (transient errors only)
_RETRIABLE_EXCEPTIONS = (DatadisServerError, DatadisTimeoutError, DatadisConnectionError)


class DatadisClient:
    """Async HTTP client wrapping the Datadis REST API V2.

    Usage::

        auth = AuthManager(settings)
        async with DatadisClient(settings, auth) as client:
            supplies = await client.get_supplies_v2()
    """

    def __init__(self, settings: Settings, auth_manager: AuthManager) -> None:
        self._settings = settings
        self._auth = auth_manager
        self._base_url = settings.base_url_str
        self._http: httpx.AsyncClient | None = None
        self._log = logger.bind(component="datadis_client")

    # ── Lifecycle ─────────────────────────────────────────────────────────────

    async def __aenter__(self) -> DatadisClient:
        if not self._settings.http_ssl_verify:
            self._log.warning(
                "ssl_verification_disabled",
                reason="HTTP_SSL_VERIFY=false in config — only use in trusted networks",
            )
        self._http = httpx.AsyncClient(
            base_url=self._base_url,
            timeout=httpx.Timeout(self._settings.http_timeout),
            follow_redirects=False,
            verify=self._settings.http_ssl_verify,
        )
        return self

    async def __aexit__(self, *_: object) -> None:
        if self._http is not None:
            await self._http.aclose()
            self._http = None

    # ── Core request machinery ────────────────────────────────────────────────

    async def _request(
        self,
        endpoint: str,
        params: dict[str, Any] | None = None,
        request_id: str | None = None,
    ) -> Any:
        """Perform a GET request with retries and auth handling.

        Retry policy:
            - ``DatadisServerError``, ``DatadisTimeoutError``, ``DatadisConnectionError``:
              exponential backoff up to ``http_max_retries`` attempts.
            - ``DatadisAuthError`` (401): invalidate token and retry exactly once
              inside ``_execute`` before propagating.
            - All other exceptions: raise immediately without retrying.
        """
        if self._http is None:
            raise RuntimeError(
                "DatadisClient must be used as an async context manager"
            )

        rid = request_id or str(uuid.uuid4())
        log = self._log.bind(request_id=rid, endpoint=endpoint)

        async for attempt in AsyncRetrying(
            stop=stop_after_attempt(self._settings.http_max_retries),
            wait=wait_exponential(
                multiplier=self._settings.http_retry_backoff,
                min=1,
                max=30,
            ),
            retry=retry_if_exception_type(_RETRIABLE_EXCEPTIONS),
            reraise=True,
        ):
            with attempt:
                result = await self._execute(endpoint, params, log, rid)

        return result

    async def _execute(
        self,
        endpoint: str,
        params: dict[str, Any] | None,
        log: Any,
        request_id: str,
    ) -> Any:
        """Single attempt: inject auth header, send request, parse response.

        On 401: invalidates token and retries the request once with a fresh
        token before raising ``DatadisAuthError``.
        """
        try:
            return await self._send(endpoint, params, log)
        except DatadisAuthError:
            # Token expired mid-session: invalidate, re-login, retry once
            log.info("token_expired_retrying_after_refresh", request_id=request_id)
            await self._auth.invalidate()
            return await self._send(endpoint, params, log)

    async def _send(
        self,
        endpoint: str,
        params: dict[str, Any] | None,
        log: Any,
    ) -> Any:
        """Send the HTTP GET, inject the current bearer token."""
        assert self._http is not None  # guarded by __aenter__

        token = await self._auth.get_token()
        clean_params = {k: v for k, v in (params or {}).items() if v is not None}
        start = time.monotonic()

        try:
            response = await self._http.get(
                endpoint,
                params=clean_params,
                headers={"Authorization": f"Bearer {token}"},
            )
        except httpx.TimeoutException as exc:
            log.warning("request_timeout")
            raise DatadisTimeoutError() from exc
        except httpx.RequestError as exc:
            log.warning("request_error", error=str(exc))
            raise DatadisConnectionError(f"Connection error: {exc}") from exc

        elapsed_ms = round((time.monotonic() - start) * 1000, 2)
        log.info(
            "request_completed",
            http_status=response.status_code,
            execution_time_ms=elapsed_ms,
        )

        if response.status_code == 200:
            return response.json()

        self._raise_for_status(response, log)

    @staticmethod
    def _raise_for_status(response: httpx.Response, log: Any) -> None:
        """Map HTTP error codes to typed exceptions."""
        status = response.status_code

        if status == 400:
            log.warning("validation_error", body_preview=response.text[:200])
            raise DatadisValidationError(f"Bad request: {response.text[:200]}")

        if status == 401:
            raise DatadisAuthError("Token expired or invalid")

        if status == 403:
            log.warning("forbidden")
            raise DatadisForbiddenError()

        if status == 404:
            raise DatadisNotFoundError()

        if status == 429:
            retry_after_raw = response.headers.get("Retry-After", "60")
            try:
                retry_after = int(retry_after_raw)
            except ValueError:
                retry_after = 60
            log.warning("rate_limited", retry_after=retry_after)
            raise DatadisRateLimitError(retry_after=retry_after)

        if status >= 500:
            log.error("server_error", http_status=status)
            raise DatadisServerError(
                f"Datadis server error (HTTP {status})", status_code=status
            )

        raise DatadisServerError(
            f"Unexpected HTTP status {status}", status_code=status
        )

    # ── V2 Endpoints ──────────────────────────────────────────────────────────

    async def get_supplies_v2(
        self,
        authorized_nif: str | None = None,
        distributor_code: str | None = None,
    ) -> SuppliesResponse:
        """GET /api-private/api/get-supplies-v2

        Args:
            authorized_nif: NIF of a third party whose supplies to query.
            distributor_code: Filter results to a specific distributor.

        Returns:
            Parsed ``SuppliesResponse`` with a list of supply points.
        """
        data = await self._request(
            _EP_SUPPLIES,
            {
                "authorizedNif": authorized_nif,
                "distributorCode": distributor_code,
            },
        )
        return SuppliesResponse.model_validate(data)

    async def get_contract_detail_v2(
        self,
        cups: str,
        distributor_code: str,
        authorized_nif: str | None = None,
    ) -> ContractResponse:
        """GET /api-private/api/get-contract-detail-v2

        Args:
            cups: CUPS identifier (required).
            distributor_code: Distributor code (required).
            authorized_nif: NIF of the account owner if querying on their behalf.

        Returns:
            Parsed ``ContractResponse``.
        """
        data = await self._request(
            _EP_CONTRACT,
            {
                "cups": cups,
                "distributorCode": distributor_code,
                "authorizedNif": authorized_nif,
            },
        )
        return ContractResponse.model_validate(data)

    async def get_consumption_data_v2(
        self,
        cups: str,
        distributor_code: str,
        start_date: str,
        end_date: str,
        measurement_type: int,
        point_type: int,
        authorized_nif: str | None = None,
    ) -> ConsumptionResponse:
        """GET /api-private/api/get-consumption-data-v2

        Args:
            cups: CUPS identifier.
            distributor_code: Distributor code.
            start_date: Start month in YYYY/MM format.
            end_date: End month in YYYY/MM format.
            measurement_type: 0=hourly, 1=quarter-hourly.
            point_type: Supply point type (1-5).
            authorized_nif: Optional third-party NIF.

        Returns:
            Parsed ``ConsumptionResponse`` with a time-curve list.
        """
        data = await self._request(
            _EP_CONSUMPTION,
            {
                "cups": cups,
                "distributorCode": distributor_code,
                "startDate": start_date,
                "endDate": end_date,
                "measurementType": measurement_type,
                "pointType": point_type,
                "authorizedNif": authorized_nif,
            },
        )
        return ConsumptionResponse.model_validate(data)

    async def get_max_power_v2(
        self,
        cups: str,
        distributor_code: str,
        start_date: str,
        end_date: str,
        authorized_nif: str | None = None,
    ) -> MaxPowerResponse:
        """GET /api-private/api/get-max-power-v2

        Args:
            cups: CUPS identifier.
            distributor_code: Distributor code.
            start_date: Start month in YYYY/MM format.
            end_date: End month in YYYY/MM format.
            authorized_nif: Optional third-party NIF.

        Returns:
            Parsed ``MaxPowerResponse``.
        """
        data = await self._request(
            _EP_MAX_POWER,
            {
                "cups": cups,
                "distributorCode": distributor_code,
                "startDate": start_date,
                "endDate": end_date,
                "authorizedNif": authorized_nif,
            },
        )
        return MaxPowerResponse.model_validate(data)

    async def get_distributors_with_supplies_v2(
        self,
        authorized_nif: str | None = None,
    ) -> DistributorsResponse:
        """GET /api-private/api/get-distributors-with-supplies-v2

        Returns the list of distributor codes that have supplies linked to
        the authenticated account.

        Args:
            authorized_nif: Optional third-party NIF.

        Returns:
            Parsed ``DistributorsResponse``.
        """
        data = await self._request(
            _EP_DISTRIBUTORS,
            {"authorizedNif": authorized_nif},
        )
        return DistributorsResponse.model_validate(data)

    async def get_reactive_data_v2(
        self,
        cups: str,
        distributor_code: str,
        start_date: str,
        end_date: str,
        authorized_nif: str | None = None,
    ) -> ReactiveResponse:
        """GET /api-private/api/get-reactive-data-v2

        Args:
            cups: CUPS identifier.
            distributor_code: Distributor code.
            start_date: Start month in YYYY/MM format.
            end_date: End month in YYYY/MM format.
            authorized_nif: Optional third-party NIF.

        Returns:
            Parsed ``ReactiveResponse``.
        """
        data = await self._request(
            _EP_REACTIVE,
            {
                "cups": cups,
                "distributorCode": distributor_code,
                "startDate": start_date,
                "endDate": end_date,
                "authorizedNif": authorized_nif,
            },
        )
        return ReactiveResponse.model_validate(data)

    async def get_groups_v2(self) -> list[Group]:
        """GET /api-private/api/get-groups-v2

        Returns the list of supply groups available for the authenticated account.

        Returns:
            List of ``Group`` instances.
        """
        data = await self._request(_EP_GROUPS)
        if not isinstance(data, list):
            return []
        return [Group.model_validate(item) for item in data]
