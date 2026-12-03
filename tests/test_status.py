"""Test that the API wrapper can fetch and interpret the router status."""

from ipaddress import IPv4Address
from typing import Any, cast
from unittest.mock import patch

import aiohttp
import pytest
from aioresponses import aioresponses

from googlewifiapi.api import GoogleWifiAPI
from googlewifiapi.exception import (
    GoogleWifiClientError,
    GoogleWifiDataValidationError,
    GoogleWifiException,
)
from googlewifiapi.status import GoogleWifiStatus

from .conftest import RESOURCE_URL


def test_schema_validation(normal_response: dict[str, Any]) -> None:
    """Test that GoogleWifiStatus validates sample data correctly."""
    status = GoogleWifiStatus.from_dict(normal_response)

    assert status.dns.mode == "automatic"
    assert status.dns.servers == [
        IPv4Address("75.75.75.75"),
        IPv4Address("75.75.76.76"),
    ]

    assert status.setup_state == "GWIFI_OOBE_COMPLETE"

    assert status.software.blocking_update == 1
    assert status.software.software_version == "softwareVersion"
    assert status.software.update_channel == "stable-channel"
    assert status.software.update_new_version == "0.0.0.0"
    assert status.software.update_progress == 0.0
    assert status.software.update_required is False
    assert status.software.update_status == "idle"

    assert status.system.country_code == "us"
    assert isinstance(status.system.country_code, str)
    assert status.system.group_role == "root"
    assert status.system.hardware_id == "GALE [REDACTED]"
    assert status.system.lan0_link is False
    assert status.system.led_animation == "CONNECTED"
    assert status.system.led_intensity == 6
    assert status.system.model_id == "modelId"
    assert (
        status.system.oobe_detailed_status
        == "JOIN_AND_REGISTRATION_STAGE_DEVICE_ONLINE"
    )
    assert status.system.uptime == 3600
    assert status.system.last_restart is not None

    assert status.vorlon_info.migration_mode == "voobed"

    assert status.wan.captive_portal is False
    assert status.wan.ethernet_link is True
    assert status.wan.gateway_ip_address == IPv4Address("10.0.0.1")
    assert status.wan.invalid_credentials is False
    assert status.wan.ip_address is True
    assert status.wan.ip_method == "dhcp"
    assert status.wan.ip_prefix_length == 24
    assert status.wan.lease_duration_seconds == 1
    assert status.wan.local_ip_address == IPv4Address("10.0.0.10")
    assert status.wan.name_servers == [
        IPv4Address("75.75.75.75"),
        IPv4Address("75.75.76.76"),
    ]
    assert status.wan.online is True
    assert status.wan.pppoe_detected is False
    assert status.wan.vlan_scan_attempt_count == 0
    assert status.wan.vlan_scan_complete is True


@pytest.mark.parametrize("mode", ["automatic", "custom", "dhcp"])
def test_schema_validation_dns_modes(
    normal_response: dict[str, Any], mode: str
) -> None:
    """Test that all DNS modes reported by routers are accepted."""
    response = {**normal_response, "dns": {**normal_response["dns"], "mode": mode}}

    status = GoogleWifiStatus.from_dict(response)

    assert status.dns.mode == mode


def test_schema_validation_offline_wan(normal_response: dict[str, Any]) -> None:
    """Test that a mesh point without WAN details is accepted."""
    response = {
        **normal_response,
        "wan": {
            "captivePortal": False,
            "ethernetLink": False,
            "invalidCredentials": False,
            "ipAddress": False,
            "online": False,
            "pppoeDetected": False,
            "vlanScanAttemptCount": 0,
            "vlanScanComplete": False,
        },
    }

    status = GoogleWifiStatus.from_dict(response)

    assert status.wan.online is False
    assert status.wan.gateway_ip_address is None
    assert status.wan.ip_method is None
    assert status.wan.ip_prefix_length is None
    assert status.wan.lease_duration_seconds is None
    assert status.wan.local_ip_address is None
    assert status.wan.name_servers is None


class TestApiUpdate:
    """Tests whether the API wrapper can update with different conditions."""

    @pytest.mark.asyncio
    async def test_async_update_success(
        self,
        mock_success: aioresponses,
        client: GoogleWifiAPI,
        normal_response: dict[str, Any],
    ) -> None:
        """Test that a normal response updates the client's data correctly."""
        await client.async_update()

        assert client.raw_data == normal_response
        assert isinstance(client.data, GoogleWifiStatus)

    @pytest.mark.asyncio
    async def test_async_update_invalid_data_raises_validation_error(
        self,
        mock_aioresponse: aioresponses,
        client: GoogleWifiAPI,
        normal_response: dict[str, Any],
    ) -> None:
        """Test that a response missing required fields raises a validation error."""
        broken_response = {k: v for k, v in normal_response.items() if k != "wan"}
        mock_aioresponse.get(RESOURCE_URL, status=200, payload=broken_response)

        with pytest.raises(GoogleWifiDataValidationError):
            await client.async_update()

    @pytest.mark.asyncio
    async def test_async_update_empty_response_raises_validation_error(
        self, mock_aioresponse: aioresponses, client: GoogleWifiAPI
    ) -> None:
        """Test that an empty/null response body raises a validation error."""
        mock_aioresponse.get(RESOURCE_URL, status=200, payload=None)

        with pytest.raises(GoogleWifiDataValidationError):
            await client.async_update()

    @pytest.mark.asyncio
    async def test_async_update_invalid_json_raises_client_error(
        self, mock_aioresponse: aioresponses, client: "GoogleWifiAPI"
    ) -> None:
        """Test that a non-JSON response body raises a client error."""
        mock_aioresponse.get(
            RESOURCE_URL,
            status=200,
            body="not valid json{{{",
            content_type="application/json",
        )

        with pytest.raises(GoogleWifiClientError) as exc_info:
            await client.async_update()

        assert exc_info.value.__cause__ is not None
        assert str(exc_info.value)

    @pytest.mark.asyncio
    async def test_async_update_connection_error_raises_client_error(
        self, mock_unreachable: aioresponses, client: "GoogleWifiAPI"
    ) -> None:
        """Test that a connection failure raises a client error."""
        with pytest.raises(GoogleWifiClientError) as exc_info:
            await client.async_update()

        assert isinstance(exc_info.value.__cause__, aiohttp.ClientConnectionError)
        assert str(exc_info.value)

    @pytest.mark.asyncio
    async def test_async_update_server_timeout_raises_client_error(
        self, mock_aioresponse: aioresponses, client: "GoogleWifiAPI"
    ) -> None:
        """Test that an aiohttp server timeout raises a client error."""
        mock_aioresponse.get(
            RESOURCE_URL,
            exception=aiohttp.ServerTimeoutError("request timed out"),
        )

        with pytest.raises(GoogleWifiClientError) as exc_info:
            await client.async_update()

        assert isinstance(exc_info.value.__cause__, TimeoutError)
        assert "Timed out" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_async_update_total_timeout_raises_client_error(
        self, mock_aioresponse: aioresponses, client: GoogleWifiAPI
    ) -> None:
        """Test that a bare total-timeout TimeoutError is wrapped."""
        mock_aioresponse.get(RESOURCE_URL, exception=TimeoutError("total timeout"))

        with pytest.raises(GoogleWifiClientError) as exc_info:
            await client.async_update()

        assert isinstance(exc_info.value, GoogleWifiException)
        assert isinstance(exc_info.value.__cause__, TimeoutError)
        assert "Timed out" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_async_update_http_error_raises_client_error(
        self, mock_aioresponse: aioresponses, client: GoogleWifiAPI
    ) -> None:
        """Test that a non-success HTTP status raises a client error."""
        mock_aioresponse.get(RESOURCE_URL, status=500, payload={"error": "unavailable"})

        with pytest.raises(GoogleWifiClientError) as exc_info:
            await client.async_update()

        assert "HTTP 500" in str(exc_info.value)
        assert isinstance(exc_info.value.__cause__, aiohttp.ClientResponseError)

    @pytest.mark.asyncio
    async def test_async_update_closed_session_raises_client_error(self) -> None:
        """Test that a closed session raises a client error."""
        session = aiohttp.ClientSession()
        await session.close()
        client = GoogleWifiAPI(sess=session)

        with pytest.raises(GoogleWifiClientError) as exc_info:
            await client.async_update()

        assert isinstance(exc_info.value.__cause__, RuntimeError)
        assert "Session is closed" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_async_update_unexpected_error_raises_generic_exception(
        self,
        mock_success: aioresponses,
        client: GoogleWifiAPI,
    ) -> None:
        """Test unexpected schema parsing failure raises generic exception."""
        with (
            patch(
                "googlewifiapi.status.GoogleWifiStatus.from_dict",
                side_effect=RuntimeError("boom"),
            ),
            pytest.raises(GoogleWifiException) as exc_info,
        ):
            await client.async_update()

        assert isinstance(exc_info.value.__cause__, RuntimeError)
        assert "boom" in str(exc_info.value)
        assert not isinstance(exc_info.value, GoogleWifiClientError)

    @pytest.mark.asyncio
    async def test_failed_validation_keeps_last_good_status(
        self,
        mock_aioresponse: aioresponses,
        client: GoogleWifiAPI,
        normal_response: dict[str, Any],
    ) -> None:
        """Test that a bad payload does not replace the previous status."""
        mock_aioresponse.get(RESOURCE_URL, status=200, payload=normal_response)
        await client.async_update()
        previous = client.data

        mock_aioresponse.get(RESOURCE_URL, status=200, payload={"nope": True})
        with pytest.raises(GoogleWifiDataValidationError):
            await client.async_update()

        assert client.data is previous
        assert client.raw_data == normal_response


class TestApiHost:
    """Tests for host values that cannot form a status URL."""

    @pytest.mark.parametrize(
        "host",
        [
            "",
            "   ",
            "1.1.1.1:abc",
            "::1",
            "http://192.168.86.1",
            "192.168.86.1/extra",
            "192.168.86.1?x=1",
            "user:pass@192.168.86.1",
            "not a host",
        ],
    )
    def test_invalid_host_raises_client_error(self, host: str) -> None:
        """Test that an unusable host is a library error, not a built-in."""
        with pytest.raises(GoogleWifiClientError) as exc_info:
            GoogleWifiAPI(host)

        assert isinstance(exc_info.value, GoogleWifiException)
        assert str(exc_info.value)

    def test_non_string_host_raises_client_error(self) -> None:
        """Test that a non-string host raises a client error."""
        with pytest.raises(GoogleWifiClientError):
            GoogleWifiAPI(cast(str, None))

    @pytest.mark.asyncio
    async def test_host_with_port_is_accepted(
        self, session: aiohttp.ClientSession
    ) -> None:
        """Test that a host may include a numeric port."""
        client = GoogleWifiAPI("127.0.0.1:9", sess=session)

        assert str(client._resource) == "http://127.0.0.1:9/api/v1/status"

    @pytest.mark.asyncio
    async def test_ipv6_host_is_accepted(self, session: aiohttp.ClientSession) -> None:
        """Test that a bracketed IPv6 host is accepted."""
        client = GoogleWifiAPI("[::1]", sess=session)

        assert client._resource.host == "::1"
        assert str(client._resource) == "http://[::1]/api/v1/status"
