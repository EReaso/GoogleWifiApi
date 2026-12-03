"""Google Wifi API wrapper."""

from typing import Any

import aiohttp
from yarl import URL

from .const import DEFAULT_HOST, ENDPOINT
from .exception import (
    GoogleWifiClientError,
    GoogleWifiDataValidationError,
    GoogleWifiException,
)
from .status import GoogleWifiStatus

# Request failures other than TimeoutError. TimeoutError is an OSError, so it
# has its own handler and is not listed here.
_REQUEST_ERRORS = (aiohttp.ClientError, OSError, ValueError, RuntimeError)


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
        except TimeoutError as err:
            raise GoogleWifiClientError(
                f"Timed out requesting status from {self._resource}."
            ) from err
        except _REQUEST_ERRORS as err:
            raise GoogleWifiClientError(
                _client_error_message(self._resource, err)
            ) from err

        if not isinstance(raw_data, dict):
            raise GoogleWifiDataValidationError(
                "The router provided data that could not be validated. "
                f"Raw data: {raw_data}"
            )

        try:
            parsed = GoogleWifiStatus.from_dict(raw_data)
        except (LookupError, TypeError, ValueError) as err:
            raise GoogleWifiDataValidationError(
                "The router provided data that could not be validated. "
                f"Raw data: {raw_data}"
            ) from err
        except Exception as err:
            raise GoogleWifiException(
                f"Unexpected error while reading status from {self._resource}: {err}"
            ) from err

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
        raise GoogleWifiClientError(
            f"Host must be a non-empty hostname or IP address, got {host!r}."
        )

    try:
        resource = URL(f"http://{host}{ENDPOINT}")
    except (TypeError, ValueError) as err:
        raise GoogleWifiClientError(
            f"Host {host!r} is not a valid address: {err}"
        ) from err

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
        raise GoogleWifiClientError(f"Host {host!r} is not a valid address.")

    return resource


def _client_error_message(resource: URL, err: BaseException) -> str:
    """Describe a failed status request without dropping the underlying cause."""
    if (
        isinstance(err, aiohttp.ClientResponseError)
        and not isinstance(err, aiohttp.ContentTypeError)
        and err.status >= 400
    ):
        return (
            f"The router at {resource} returned HTTP {err.status} "
            "while requesting status."
        )
    return f"Failed to fetch status from {resource}: {err}"
