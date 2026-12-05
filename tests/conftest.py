"""Test fixtures for the API wrapper library."""

from collections.abc import AsyncGenerator
from typing import Any

import aiohttp
import pytest
from aiointercept import aiointercept
from yarl import URL

from googlewifiapi.api import GoogleWifiAPI
from googlewifiapi.const import ENDPOINT


@pytest.fixture
async def intercepted() -> AsyncGenerator[aiointercept, None]:
    """Serve router responses from a local aiohttp server."""
    async with aiointercept() as mocked:
        yield mocked


@pytest.fixture
def resource_url(intercepted: aiointercept) -> str:
    """Return the status URL on the local test server."""
    return f"{intercepted.server_url}{ENDPOINT}"


@pytest.fixture
async def session() -> AsyncGenerator[aiohttp.ClientSession, None]:
    """Provide a real aiohttp session."""
    async with aiohttp.ClientSession() as s:
        yield s


@pytest.fixture
async def client(
    session: aiohttp.ClientSession, intercepted: aiointercept
) -> AsyncGenerator[GoogleWifiAPI, None]:
    """Provide a GoogleWifiAPI instance pointed at the local test server."""
    server = URL(intercepted.server_url)
    assert server.host is not None
    assert server.port is not None
    yield GoogleWifiAPI(host=f"{server.host}:{server.port}", sess=session)


@pytest.fixture
async def mock_success(
    intercepted: aiointercept,
    resource_url: str,
    normal_response: dict[str, Any],
) -> aiointercept:
    """Mock a successful API response."""
    intercepted.get(resource_url, status=200, payload=normal_response)
    return intercepted


@pytest.fixture
async def mock_unreachable(
    intercepted: aiointercept, resource_url: str
) -> aiointercept:
    """Mock an unreachable API response."""
    intercepted.get(resource_url, exception=True)
    return intercepted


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
