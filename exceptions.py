"""Typed exception hierarchy for Datadis API errors.

All exceptions carry:
  - ``message``: human-readable description
  - ``status_code``: the originating HTTP status code (None for network errors)

The ``to_dict()`` method produces the normalized error format expected by MCP tools.
"""
from __future__ import annotations


class DatadisError(Exception):
    """Base class for all Datadis-related errors."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code

    def to_dict(self) -> dict[str, object]:
        """Return a normalized error dict for MCP tool responses."""
        return {
            "success": False,
            "source": "datadis",
            "error_code": str(self.status_code) if self.status_code is not None else "unknown",
            "message": self.message,
        }


class DatadisAuthError(DatadisError):
    """HTTP 401 — Authentication failed or token expired."""

    def __init__(self, message: str = "Authentication failed") -> None:
        super().__init__(message, status_code=401)


class DatadisForbiddenError(DatadisError):
    """HTTP 403 — Access forbidden; insufficient authorization."""

    def __init__(self, message: str = "Access forbidden") -> None:
        super().__init__(message, status_code=403)


class DatadisNotFoundError(DatadisError):
    """HTTP 404 — Requested resource does not exist."""

    def __init__(self, message: str = "Resource not found") -> None:
        super().__init__(message, status_code=404)


class DatadisValidationError(DatadisError):
    """HTTP 400 — Invalid request parameters."""

    def __init__(self, message: str = "Invalid request parameters") -> None:
        super().__init__(message, status_code=400)


class DatadisRateLimitError(DatadisError):
    """HTTP 429 — Rate limit exceeded."""

    def __init__(
        self,
        message: str = "Rate limit exceeded",
        retry_after: int | None = None,
    ) -> None:
        super().__init__(message, status_code=429)
        self.retry_after = retry_after


class DatadisServerError(DatadisError):
    """HTTP 5xx — Datadis server-side error."""

    def __init__(
        self,
        message: str = "Datadis server error",
        status_code: int = 500,
    ) -> None:
        super().__init__(message, status_code=status_code)


class DatadisTimeoutError(DatadisError):
    """Request timed out before receiving a response."""

    def __init__(self, message: str = "Request timed out") -> None:
        super().__init__(message, status_code=None)


class DatadisConnectionError(DatadisError):
    """Network-level connection error (DNS failure, refused, etc.)."""

    def __init__(self, message: str = "Connection failed") -> None:
        super().__init__(message, status_code=None)
