"""Exceptions for the Google Wifi API Wrapper.

Each class has a short message that is safe to show to a person. The original
failure is chained as ``__cause__``.
"""

from typing import Any


class GoogleWifiException(Exception):
    """Raised when the wrapper fails while reading router status."""


class GoogleWifiClientError(GoogleWifiException):
    """Raised when the wrapper cannot complete a request to the router."""


class GoogleWifiInvalidHostError(GoogleWifiClientError):
    """Raised when a host cannot form the status URL."""

    host: object

    def __init__(self, host: object) -> None:
        """Record the rejected host."""
        super().__init__(f"{host!r} is not a valid router address.")
        self.host = host


class GoogleWifiTimeoutError(GoogleWifiClientError):
    """Raised when the router does not respond before the timeout."""

    def __init__(self) -> None:
        """Use the timeout message."""
        super().__init__("The router did not respond in time.")


class GoogleWifiConnectionError(GoogleWifiClientError):
    """Raised when the router cannot be reached."""

    def __init__(self) -> None:
        """Use the connection message."""
        super().__init__("Could not connect to the router.")


class GoogleWifiHttpError(GoogleWifiClientError):
    """Raised when the router returns an HTTP error status."""

    status: int

    def __init__(self, status: int) -> None:
        """Record the HTTP status code."""
        super().__init__(f"The router returned HTTP {status}.")
        self.status = status


class GoogleWifiResponseError(GoogleWifiClientError):
    """Raised when the response body cannot be read as JSON."""

    def __init__(self) -> None:
        """Use the unreadable-response message."""
        super().__init__("The router sent a response that could not be read.")


class GoogleWifiSessionError(GoogleWifiClientError):
    """Raised when the supplied client session is closed."""

    def __init__(self) -> None:
        """Use the closed-session message."""
        super().__init__("The HTTP session is closed.")


class GoogleWifiDataValidationError(GoogleWifiException):
    """Raised when the status JSON does not match the expected schema."""

    raw_data: Any

    def __init__(self, raw_data: Any) -> None:
        """Record the payload without putting it in the message."""
        super().__init__("The router sent status in an unexpected format.")
        self.raw_data = raw_data
