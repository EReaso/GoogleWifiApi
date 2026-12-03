"""Google Wifi API wrapper."""

from typing import Any, NoReturn

import aiohttp
from yarl import URL

from .const import DEFAULT_HOST, ENDPOINT
from .exception import (
    GoogleWifiClientError,
    GoogleWifiConnectionError,
    GoogleWifiDataValidationError,
    GoogleWifiException,
    GoogleWifiHttpError,
    GoogleWifiInvalidHostError,
    GoogleWifiResponseError,
    GoogleWifiSessionError,
    GoogleWifiTimeoutError,
)
from .status import GoogleWifiStatus

# Built-in and aiohttp failures that a status request can raise.
_REQUEST_ERRORS = (aiohttp.ClientError, OSError, ValueError, RuntimeError)
_UNEXPECTED_MESSAGE = "Something went wrong while reading the router status."
_REQUEST_MESSAGE = "Could not request status from the router."


class GoogleWifiAPI:
    """Get the latest data and update the states."""

    raw_data: dict[str, Any] | None = None
    available: bool = True
    _resource: URL
    data: GoogleWifiStatus | None = None
    sess: aiohttp.ClientSession

    def __init__(
        self, host: str = DEFAULT_HOST, sess: aiohttp.ClientSession | None = None
    ) -> None:
        """Initialize the API wrapper."""
        self._resource = _resource_for_host(host)
        self.sess = sess or aiohttp.ClientSession()

    async def async_update(self) -> GoogleWifiStatus:
        """Get the latest data from the router."""
        try:
            raw_data = await self._fetch_raw_data()
        except _REQUEST_ERRORS as err:
            _raise_for_request_error(err)

        if not isinstance(raw_data, dict):
            raise GoogleWifiDataValidationError(raw_data)

        try:
            parsed = GoogleWifiStatus.from_dict(raw_data)
        except (LookupError, TypeError, ValueError) as err:
            raise GoogleWifiDataValidationError(raw_data) from err
        except Exception as err:
            raise GoogleWifiException(_UNEXPECTED_MESSAGE) from err

        self.raw_data = raw_data
        self.data = parsed
        return parsed

    async def _fetch_raw_data(self) -> Any:
        """GET the status endpoint and decode the JSON body."""
        async with self.sess.get(self._resource) as resp:
            resp.raise_for_status()
            return await resp.json()


def _resource_for_host(host: str) -> URL:
    """Build the status URL, or raise if host cannot form one."""
    if (
        not isinstance(host, str)
        or not host.strip()
        or any(character.isspace() for character in host)
    ):
        raise GoogleWifiInvalidHostError(host)

    try:
        resource = URL(f"http://{host}{ENDPOINT}")
    except (TypeError, ValueError) as err:
        raise GoogleWifiInvalidHostError(host) from err

    parsed_host = resource.host
    if (
        parsed_host is None
        or not parsed_host.strip()
        or resource.path != ENDPOINT
        or resource.query_string
        or resource.fragment
        or resource.user is not None
        or resource.password is not None
    ):
        raise GoogleWifiInvalidHostError(host)

    return resource


def _raise_for_request_error(err: BaseException) -> NoReturn:
    """Raise the library error that matches a failed status request.

    ``TimeoutError`` is an ``OSError``, so it is classified before connection
    errors. ``ContentTypeError`` is a ``ClientResponseError``, so it is
    classified before HTTP status errors.
    """
    if isinstance(err, TimeoutError):
        raise GoogleWifiTimeoutError from err
    if isinstance(err, aiohttp.InvalidURL):
        raise GoogleWifiInvalidHostError(str(err)) from err
    if isinstance(
        err, (aiohttp.ContentTypeError, aiohttp.ClientPayloadError, ValueError)
    ):
        raise GoogleWifiResponseError from err
    if isinstance(err, aiohttp.ClientResponseError) and err.status >= 400:
        raise GoogleWifiHttpError(err.status) from err
    if isinstance(err, RuntimeError) and "Session is closed" in str(err):
        raise GoogleWifiSessionError from err
    if isinstance(err, (aiohttp.ClientConnectionError, OSError)):
        raise GoogleWifiConnectionError from err
    raise GoogleWifiClientError(_REQUEST_MESSAGE) from err
