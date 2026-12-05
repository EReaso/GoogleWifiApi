"""Test that the API wrapper can fetch and interpret the router status."""

from ipaddress import IPv4Address
from typing import Any, cast
from unittest.mock import patch

import aiohttp
import pytest
from aiointercept import aiointercept

from googlewifiapi.api import GoogleWifiAPI
from googlewifiapi.exception import (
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
from googlewifiapi.status import GoogleWifiStatus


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
        mock_success: aiointercept,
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
        intercepted: aiointercept,
        resource_url: str,
        client: GoogleWifiAPI,
        normal_response: dict[str, Any],
    ) -> None:
        """Test that a response missing required fields raises a validation error."""
        broken_response = {k: v for k, v in normal_response.items() if k != "wan"}
        intercepted.get(resource_url, status=200, payload=broken_response)

        with pytest.raises(GoogleWifiDataValidationError) as exc_info:
            await client.async_update()

        assert str(exc_info.value) == "The router sent status in an unexpected format."
        assert exc_info.value.raw_data == broken_response
        assert repr(broken_response) not in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_async_update_empty_response_raises_validation_error(
        self,
        intercepted: aiointercept,
        resource_url: str,
        client: GoogleWifiAPI,
    ) -> None:
        """Test that an empty/null response body raises a validation error."""
        intercepted.get(
            resource_url, status=200, body="", content_type="application/json"
        )

        with pytest.raises(GoogleWifiDataValidationError) as exc_info:
            await client.async_update()

        assert exc_info.value.raw_data is None
        assert str(exc_info.value) == "The router sent status in an unexpected format."

    @pytest.mark.asyncio
    async def test_async_update_invalid_json_raises_client_error(
        self,
        intercepted: aiointercept,
        resource_url: str,
        client: "GoogleWifiAPI",
    ) -> None:
        """Test that a non-JSON response body raises a client error."""
        intercepted.get(
            resource_url,
            status=200,
            body="not valid json{{{",
            content_type="application/json",
        )

        with pytest.raises(GoogleWifiResponseError) as exc_info:
            await client.async_update()

        assert (
            str(exc_info.value) == "The router sent a response that could not be read."
        )
        assert "not valid json" not in str(exc_info.value)
        assert exc_info.value.__cause__ is not None
        assert isinstance(exc_info.value, GoogleWifiClientError)

    @pytest.mark.asyncio
    async def test_async_update_html_response_raises_response_error(
        self,
        intercepted: aiointercept,
        resource_url: str,
        client: GoogleWifiAPI,
    ) -> None:
        """Test that a non-JSON content type raises a response error."""
        intercepted.get(
            resource_url,
            status=200,
            body="<html>nope</html>",
            content_type="text/html",
        )

        with pytest.raises(GoogleWifiResponseError) as exc_info:
            await client.async_update()

        assert isinstance(exc_info.value.__cause__, aiohttp.ContentTypeError)
        assert "<html>" not in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_async_update_connection_error_raises_client_error(
        self, mock_unreachable: aiointercept, client: "GoogleWifiAPI"
    ) -> None:
        """Test that a connection failure raises a connection error."""
        with pytest.raises(GoogleWifiConnectionError) as exc_info:
            await client.async_update()

        assert str(exc_info.value) == "Could not connect to the router."
        assert isinstance(exc_info.value.__cause__, aiohttp.ClientConnectionError)
        assert isinstance(exc_info.value, GoogleWifiClientError)

    @pytest.mark.asyncio
    async def test_async_update_server_timeout_raises_client_error(
        self, client: "GoogleWifiAPI"
    ) -> None:
        """Test that an aiohttp server timeout raises a timeout error."""
        with (
            patch.object(
                client.sess,
                "get",
                side_effect=aiohttp.ServerTimeoutError("request timed out"),
            ),
            pytest.raises(GoogleWifiTimeoutError) as exc_info,
        ):
            await client.async_update()

        assert str(exc_info.value) == "The router did not respond in time."
        assert "request timed out" not in str(exc_info.value)
        assert isinstance(exc_info.value.__cause__, TimeoutError)

    @pytest.mark.asyncio
    async def test_async_update_total_timeout_raises_client_error(
        self, client: GoogleWifiAPI
    ) -> None:
        """Test that a bare total-timeout TimeoutError is wrapped.

        aiointercept can only close the connection. A client timeout is raised
        by the session before a response exists, so the session method is patched.
        """
        with (
            patch.object(
                client.sess,
                "get",
                side_effect=TimeoutError("total timeout"),
            ),
            pytest.raises(GoogleWifiTimeoutError) as exc_info,
        ):
            await client.async_update()

        assert isinstance(exc_info.value, GoogleWifiException)
        assert isinstance(exc_info.value.__cause__, TimeoutError)
        assert "total timeout" not in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_async_update_http_error_raises_client_error(
        self,
        intercepted: aiointercept,
        resource_url: str,
        client: GoogleWifiAPI,
    ) -> None:
        """Test that a non-success HTTP status raises an HTTP error."""
        intercepted.get(resource_url, status=500, payload={"error": "unavailable"})

        with pytest.raises(GoogleWifiHttpError) as exc_info:
            await client.async_update()

        assert exc_info.value.status == 500
        assert str(exc_info.value) == "The router returned HTTP 500."
        assert isinstance(exc_info.value.__cause__, aiohttp.ClientResponseError)
        assert isinstance(exc_info.value, GoogleWifiClientError)

    @pytest.mark.asyncio
    async def test_async_update_closed_session_raises_client_error(self) -> None:
        """Test that a closed session raises a session error."""
        session = aiohttp.ClientSession()
        await session.close()
        client = GoogleWifiAPI(sess=session)

        with pytest.raises(GoogleWifiSessionError) as exc_info:
            await client.async_update()

        assert str(exc_info.value) == "The HTTP session is closed."
        assert isinstance(exc_info.value.__cause__, RuntimeError)
        assert isinstance(exc_info.value, GoogleWifiClientError)

    @pytest.mark.asyncio
    async def test_async_update_unexpected_error_raises_generic_exception(
        self,
        mock_success: aiointercept,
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

        assert type(exc_info.value) is GoogleWifiException
        assert isinstance(exc_info.value.__cause__, RuntimeError)
        assert (
            str(exc_info.value)
            == "Something went wrong while reading the router status."
        )
        assert "boom" not in str(exc_info.value)
        assert not isinstance(exc_info.value, GoogleWifiClientError)

    @pytest.mark.asyncio
    async def test_failed_validation_keeps_last_good_status(
        self,
        intercepted: aiointercept,
        resource_url: str,
        client: GoogleWifiAPI,
        normal_response: dict[str, Any],
    ) -> None:
        """Test that a bad payload does not replace the previous status."""
        intercepted.get(resource_url, status=200, payload=normal_response)
        await client.async_update()
        previous = client.data

        intercepted.get(resource_url, status=200, payload={"nope": True})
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
        with pytest.raises(GoogleWifiInvalidHostError) as exc_info:
            GoogleWifiAPI(host)

        assert isinstance(exc_info.value, GoogleWifiClientError)
        assert exc_info.value.host == host
        assert str(exc_info.value) == f"{host!r} is not a valid router address."
        assert "Invalid URL" not in str(exc_info.value)

    def test_non_string_host_raises_client_error(self) -> None:
        """Test that a non-string host raises an invalid-host error."""
        with pytest.raises(GoogleWifiInvalidHostError) as exc_info:
            GoogleWifiAPI(cast(str, None))

        assert exc_info.value.host is None
        assert str(exc_info.value) == "None is not a valid router address."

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
