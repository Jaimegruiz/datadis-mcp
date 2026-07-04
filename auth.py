"""Authentication manager for the Datadis API.

Design decisions
----------------
* Token stored in memory only — never written to disk, never logged.
* ``asyncio.Lock`` prevents concurrent login races (double-checked locking pattern).
* Token considered stale 5 minutes before actual expiry to avoid edge races.
* Credentials read from ``Settings.datadis_password.get_secret_value()`` at
  call time — the secret value is not held as an instance attribute.
* The login HTTP client is ephemeral (created per-login) to keep this module
  independent of the shared ``httpx.AsyncClient`` in ``DatadisClient``.
"""
from __future__ import annotations

import asyncio
import time
from typing import Final

import httpx
import structlog

from config import Settings
from exceptions import DatadisAuthError

logger = structlog.get_logger(__name__)

# Datadis auth endpoint (not versioned — login predates V2 scheme)
_LOGIN_ENDPOINT: Final[str] = "/nikola-auth/tokens/login"

# Refresh the token this many seconds before it actually expires to avoid
# sending requests with a token that expires in-flight.
_REFRESH_MARGIN_SECONDS: Final[int] = 300  # 5 minutes

# Datadis tokens are valid for 1 hour per their documentation.
_DEFAULT_TOKEN_TTL_SECONDS: Final[float] = 3_600.0


class AuthManager:
    """Manages the Datadis bearer-token lifecycle.

    Usage::

        auth = AuthManager(settings)
        token = await auth.get_token()   # auto-logs in on first call
        await auth.invalidate()          # call after receiving a 401
        token = await auth.get_token()   # will re-login transparently
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._token: str | None = None
        self._acquired_at: float = 0.0
        self._token_ttl: float = _DEFAULT_TOKEN_TTL_SECONDS
        self._lock: asyncio.Lock = asyncio.Lock()
        self._log = logger.bind(component="auth_manager")

    # ── Public interface ──────────────────────────────────────────────────────

    @property
    def is_authenticated(self) -> bool:
        """Return True if a non-expired token is held in memory."""
        if self._token is None:
            return False
        elapsed = time.monotonic() - self._acquired_at
        return elapsed < (self._token_ttl - _REFRESH_MARGIN_SECONDS)

    async def get_token(self) -> str:
        """Return a valid bearer token, refreshing if necessary.

        Raises:
            DatadisAuthError: if login fails after obtaining the lock.
        """
        if not self.is_authenticated:
            await self._refresh()
        # is_authenticated is True here — _token is not None
        return self._token  # type: ignore[return-value]

    async def invalidate(self) -> None:
        """Invalidate the current token (call when a 401 is received)."""
        async with self._lock:
            self._token = None
            self._acquired_at = 0.0
        self._log.debug("token_invalidated")

    # ── Internal helpers ──────────────────────────────────────────────────────

    async def _refresh(self) -> None:
        """Obtain the lock and call _login (double-checked locking)."""
        async with self._lock:
            # Another coroutine may have already logged in while we waited.
            if self.is_authenticated:
                return
            await self._login()

    async def _login(self) -> None:
        """Perform the actual HTTP login and store the token in memory.

        The password is retrieved from ``SecretStr`` at call time and
        discarded immediately after the request completes.
        """
        url = f"{self._settings.base_url_str}{_LOGIN_ENDPOINT}"
        self._log.info("authenticating", endpoint=_LOGIN_ENDPOINT)

        # Use a short-lived client — login happens rarely (once per hour)
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(self._settings.http_timeout),
            verify=self._settings.http_ssl_verify,
        ) as client:
            try:
                response = await client.post(
                    url,
                    data={
                        "username": self._settings.datadis_username,
                        # Retrieve secret value at call time; do not hold reference
                        "password": self._settings.datadis_password.get_secret_value(),
                    },
                )
            except httpx.TimeoutException as exc:
                self._log.warning("login_timeout")
                raise DatadisAuthError("Login request timed out") from exc
            except httpx.RequestError as exc:
                self._log.warning("login_connection_error", error=str(exc))
                raise DatadisAuthError(f"Login connection failed: {exc}") from exc

        if response.status_code != 200:
            self._log.error("login_failed", http_status=response.status_code)
            raise DatadisAuthError(
                f"Authentication failed — HTTP {response.status_code}"
            )

        token = self._parse_token(response)
        # Store token; do not log the value
        self._token = token
        self._acquired_at = time.monotonic()
        self._log.info("authenticated_successfully")

    @staticmethod
    def _parse_token(response: httpx.Response) -> str:
        """Extract the bearer token from the login response.

        Datadis returns the token as plain text in the response body.
        Defensively also handles a JSON payload with ``token`` or
        ``access_token`` keys, in case the API format ever changes.
        """
        content_type = response.headers.get("content-type", "")

        if "application/json" in content_type:
            try:
                body = response.json()
                token = (
                    body.get("token")
                    or body.get("access_token")
                    or body.get("Bearer")
                )
                if token and isinstance(token, str):
                    return token.strip()
            except Exception:  # noqa: S110
                pass  # fallback to plain-text parsing below

        # Default: plain text body
        token = response.text.strip()
        if not token:
            raise DatadisAuthError("Empty token received from Datadis login endpoint")
        return token
