"""Tests for utils — security masking functions."""
from __future__ import annotations

from utils.security import mask_nif, mask_password, mask_token


class TestMaskNif:
    def test_standard_nif(self) -> None:
        result = mask_nif("12345678A")
        assert result.startswith("123")
        assert result.endswith("8A")
        assert "*" in result
        assert "4567" not in result

    def test_nie_format(self) -> None:
        result = mask_nif("X1234567B")
        assert result.startswith("X12")
        assert "*" in result

    def test_none_returns_stars(self) -> None:
        assert mask_nif(None) == "***"

    def test_empty_string_returns_stars(self) -> None:
        assert mask_nif("") == "***"

    def test_short_nif_returns_stars(self) -> None:
        assert mask_nif("AB") == "***"

    def test_never_raises(self) -> None:
        # Must not raise on any input
        for val in [None, "", "A", "AB", "ABC", "12345678A", "X" * 50]:
            mask_nif(val)  # type: ignore[arg-type]


class TestMaskToken:
    def test_long_token(self) -> None:
        token = "eyJhbGciOiJIUzI1NiJ9.payload.signature"
        result = mask_token(token)
        assert result.startswith("eyJhbG")
        assert result.endswith(token[-4:])
        assert "***" in result

    def test_none_returns_stars(self) -> None:
        assert mask_token(None) == "***"

    def test_short_token_returns_stars(self) -> None:
        assert mask_token("short") == "***"

    def test_never_reveals_full_token(self) -> None:
        token = "supersecrettoken1234567890"
        result = mask_token(token)
        assert token not in result


class TestMaskPassword:
    def test_always_returns_fixed_mask(self) -> None:
        assert mask_password("anypassword") == "********"
        assert mask_password(None) == "********"
        assert mask_password("") == "********"
