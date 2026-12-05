"""Test fixtures for the API wrapper library."""

import inspect
from collections.abc import AsyncGenerator, Generator
from types import SimpleNamespace
from typing import Any

import aiohttp
import pytest
from aioresponses import aioresponses

from googlewifiapi.api import GoogleWifiAPI
from googlewifiapi.const import DEFAULT_HOST, ENDPOINT

RESOURCE_URL = f"http://{DEFAULT_HOST}{ENDPOINT}"


def _support_aiohttp_314_responses() -> None:
    """Let aioresponses construct responses on aiohttp 3.14 and newer.

    aiohttp 3.14 requires ``stream_writer``. aioresponses 0.7.9 still omits it.
    A request that aioresponses has already finished has written nothing, so a
    writer whose ``output_size`` is zero matches that state.
    """
    parameter = inspect.signature(aiohttp.ClientResponse.__init__).parameters.get(
        "stream_writer"
    )
    if parameter is None or parameter.default is not inspect.Parameter.empty:
        return

    original_init = aiohttp.ClientResponse.__init__

    def _init(self: aiohttp.ClientResponse, *args: Any, **kwargs: Any) -> None:
        kwargs.setdefault("stream_writer", SimpleNamespace(output_size=0))
        original_init(self, *args, **kwargs)

    # aioresponses calls this constructor and cannot pass the new argument.
    aiohttp.ClientResponse.__init__ = _init  # type: ignore[method-assign]


_support_aiohttp_314_responses()


@pytest.fixture
def mock_aioresponse() -> Generator[aioresponses, None, None]:
    """Activate aioresponses for the duration of a test."""
    with aioresponses() as m:
        yield m


@pytest.fixture
async def session() -> AsyncGenerator[aiohttp.ClientSession, None]:
    """Provide a real aiohttp session for aioresponses to intercept."""
    async with aiohttp.ClientSession() as s:
        yield s


@pytest.fixture
async def client(session: aiohttp.ClientSession) -> AsyncGenerator[GoogleWifiAPI, None]:
    """Provide a GoogleWifiAPI instance under test."""
    yield GoogleWifiAPI(host=DEFAULT_HOST, sess=session)


@pytest.fixture
async def mock_success(
    mock_aioresponse: aioresponses, normal_response: dict[str, Any]
) -> aioresponses:
    """Mock a successful API response."""
    mock_aioresponse.get(RESOURCE_URL, status=200, payload=normal_response)
    return mock_aioresponse


@pytest.fixture
async def mock_unreachable(mock_aioresponse: aioresponses) -> aioresponses:
    """Mock an unreachable API response."""
    mock_aioresponse.get(
        RESOURCE_URL, exception=aiohttp.ClientConnectionError("connection refused")
    )
    return mock_aioresponse


@pytest.fixture
def normal_response() -> dict[str, Any]:
    """Return a normal response from the API."""
    return {
        "dns": {"mode": "automatic", "servers": ["75.75.75.75", "75.75.76.76"]},
        "setupState": "GWIFI_OOBE_COMPLETE",
        "software": {
            "blockingUpdate": 1,
            "softwareVersion": "softwareVersion",
            "updateChannel": "stable-channel",
            "updateNewVersion": "0.0.0.0",
            "updateProgress": 0.0,
            "updateRequired": False,
            "updateStatus": "idle",
        },
        "system": {
            "countryCode": "us",
            "groupRole": "root",
            "hardwareId": "GALE [REDACTED]",
            "lan0Link": False,
            "ledAnimation": "CONNECTED",
            "ledIntensity": 6,
            "modelId": "modelId",
            "oobeDetailedStatus": "JOIN_AND_REGISTRATION_STAGE_DEVICE_ONLINE",
            "uptime": 3600,
        },
        "vorlonInfo": {"migrationMode": "voobed"},
        "wan": {
            "captivePortal": False,
            "ethernetLink": True,
            "gatewayIpAddress": "10.0.0.1",
            "invalidCredentials": False,
            "ipAddress": True,
            "ipMethod": "dhcp",
            "ipPrefixLength": 24,
            "leaseDurationSeconds": 1,
            "localIpAddress": "10.0.0.10",
            "nameServers": ["75.75.75.75", "75.75.76.76"],
            "online": True,
            "pppoeDetected": False,
            "vlanScanAttemptCount": 0,
            "vlanScanComplete": True,
        },
    }
