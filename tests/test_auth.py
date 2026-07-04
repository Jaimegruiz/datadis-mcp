"""Tests for auth.py — AuthManager token lifecycle."""
from __future__ import annotations

import httpx
import pytest
import respx

from auth import _LOGIN_ENDPOINT, AuthManager
from exceptions import DatadisAuthError

BASE_URL = "https://test.datadis.es"
LOGIN_URL = f"{BASE_URL}{_LOGIN_ENDPOINT}"
FAKE_TOKEN = "eyJhbGciOiJIUzI1NiJ9.test.token"


class TestAuthManagerInitialState:
    def test_is_not_authenticated_initially(self, auth_manager: AuthManager) -> None:
        assert auth_manager.is_authenticated is False

    def test_token_is_none_initially(self, auth_manager: AuthManager) -> None:
        # Access internal state only in tests — verify token starts as None
        assert auth_manager._token is None


class TestAuthManagerLogin:
    @respx.mock
    async def test_get_token_performs_login(
        self, auth_manager: AuthManager
    ) -> None:
        respx.post(LOGIN_URL).mock(
            return_value=httpx.Response(200, text=FAKE_TOKEN)
        )
        token = await auth_manager.get_token()
        assert token == FAKE_TOKEN

    @respx.mock
    async def test_is_authenticated_after_login(
        self, auth_manager: AuthManager
    ) -> None:
        respx.post(LOGIN_URL).mock(
            return_value=httpx.Response(200, text=FAKE_TOKEN)
        )
        await auth_manager.get_token()
        assert auth_manager.is_authenticated is True

    @respx.mock
    async def test_second_get_token_returns_cached(
        self, auth_manager: AuthManager
    ) -> None:
        # Login should only be called ONCE even if get_token() is called twice
        route = respx.post(LOGIN_URL).mock(
            return_value=httpx.Response(200, text=FAKE_TOKEN)
        )
        await auth_manager.get_token()
        await auth_manager.get_token()
        assert route.call_count == 1

    @respx.mock
    async def test_login_with_json_response(
        self, auth_manager: AuthManager
    ) -> None:
        """Auth manager should also handle JSON token payloads."""
        respx.post(LOGIN_URL).mock(
            return_value=httpx.Response(
                200,
                json={"token": FAKE_TOKEN},
                headers={"content-type": "application/json"},
            )
        )
        token = await auth_manager.get_token()
        assert token == FAKE_TOKEN

    @respx.mock
    async def test_failed_login_raises_auth_error(
        self, auth_manager: AuthManager
    ) -> None:
        respx.post(LOGIN_URL).mock(
            return_value=httpx.Response(401, text="Unauthorized")
        )
        with pytest.raises(DatadisAuthError):
            await auth_manager.get_token()

    @respx.mock
    async def test_empty_token_raises_auth_error(
        self, auth_manager: AuthManager
    ) -> None:
        respx.post(LOGIN_URL).mock(
            return_value=httpx.Response(200, text="   ")
        )
        with pytest.raises(DatadisAuthError):
            await auth_manager.get_token()

    @respx.mock
    async def test_timeout_raises_auth_error(
        self, auth_manager: AuthManager
    ) -> None:
        respx.post(LOGIN_URL).mock(side_effect=httpx.TimeoutException("timeout"))
        with pytest.raises(DatadisAuthError, match="timed out"):
            await auth_manager.get_token()

    @respx.mock
    async def test_connection_error_raises_auth_error(
        self, auth_manager: AuthManager
    ) -> None:
        respx.post(LOGIN_URL).mock(
            side_effect=httpx.ConnectError("connection refused")
        )
        with pytest.raises(DatadisAuthError):
            await auth_manager.get_token()


class TestAuthManagerInvalidation:
    @respx.mock
    async def test_invalidate_clears_token(
        self, auth_manager: AuthManager
    ) -> None:
        respx.post(LOGIN_URL).mock(
            return_value=httpx.Response(200, text=FAKE_TOKEN)
        )
        await auth_manager.get_token()
        assert auth_manager.is_authenticated is True

        await auth_manager.invalidate()
        assert auth_manager.is_authenticated is False
        assert auth_manager._token is None

    @respx.mock
    async def test_get_token_after_invalidate_re_authenticates(
        self, auth_manager: AuthManager
    ) -> None:
        route = respx.post(LOGIN_URL).mock(
            return_value=httpx.Response(200, text=FAKE_TOKEN)
        )
        await auth_manager.get_token()  # first login
        await auth_manager.invalidate()
        await auth_manager.get_token()  # second login after invalidation
        assert route.call_count == 2
