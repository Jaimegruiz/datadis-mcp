"""Security utilities — masking of sensitive values in logs and outputs.

Rules enforced here match the architecture specification:
  - NIF / NIE: mask everything except first 3 and last 2 characters.
  - Bearer tokens: show only the first 6 and last 4 characters.
  - CUPS identifiers: considered non-sensitive (they are meter IDs, not PII).

These functions must NEVER raise — they are called inside log processors
where exceptions would suppress the original log event.
"""
from __future__ import annotations

_MASK_CHAR = "*"


def mask_nif(nif: str | None) -> str:
    """Return a partially masked NIF/NIE safe for log output.

    Examples::

        mask_nif("12345678A")   → "123****8A"
        mask_nif("X1234567B")   → "X12****7B"
        mask_nif(None)          → "***"
        mask_nif("AB")          → "***"  (too short to mask safely)
    """
    if not nif:
        return "***"
    if len(nif) < 5:
        return _MASK_CHAR * 3

    visible_start = 3
    visible_end = 2
    masked_len = max(0, len(nif) - visible_start - visible_end)
    return nif[:visible_start] + (_MASK_CHAR * masked_len) + nif[-visible_end:]


def mask_token(token: str | None) -> str:
    """Return a partially masked bearer token safe for log output.

    Examples::

        mask_token("eyJhbGciOiJIUzI1NiJ9.abc.xyz") → "eyJhbG***xyz"
        mask_token(None) → "***"
        mask_token("short") → "***"
    """
    if not token:
        return "***"
    if len(token) < 10:
        return _MASK_CHAR * 3

    return token[:6] + _MASK_CHAR * 3 + token[-4:]


def mask_password(password: str | None) -> str:
    """Always return a fixed mask — passwords must never appear in logs."""
    return _MASK_CHAR * 8
