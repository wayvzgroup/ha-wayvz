"""Config flow tests."""

from __future__ import annotations

import aiohttp
import pytest

from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_API_KEY
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)

from custom_components.wayvz.const import CONF_RECIPIENTS, CONF_SENDER, DOMAIN

from .conftest import API_KEY, MESSAGES_URL


async def _start(hass: HomeAssistant):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    return result


async def test_user_flow_success(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """A working key creates the entry and only reads, never sends."""
    aioclient_mock.get(MESSAGES_URL, json={"results": [], "nextCursor": None})
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: f" {API_KEY} ", CONF_SENDER: "MyBrand"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "WAYVZ SMS (sandbox)"
    assert result["data"] == {CONF_API_KEY: API_KEY}
    assert result["options"] == {CONF_SENDER: "MyBrand", CONF_RECIPIENTS: []}

    method, url, _data, headers = aioclient_mock.mock_calls[0]
    assert method == "GET"
    assert str(url).startswith(MESSAGES_URL)
    assert url.query.get("limit") == "1"
    assert headers["Authorization"] == f"Bearer {API_KEY}"
    assert not any(call[0] == "POST" for call in aioclient_mock.mock_calls)


@pytest.mark.parametrize(
    ("mock_kwargs", "error"),
    [
        (
            {"status": 401, "json": {"error": {"code": "UNAUTHORIZED", "message": "A valid API key is required."}}},
            "invalid_auth",
        ),
        (
            {"status": 403, "json": {"error": {"code": "IP_NOT_ALLOWED", "message": "no"}}},
            "ip_not_allowed",
        ),
        ({"status": 500, "text": "oops"}, "unknown"),
        ({"exc": aiohttp.ClientError()}, "cannot_connect"),
        ({"exc": TimeoutError()}, "cannot_connect"),
    ],
)
async def test_user_flow_errors(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_kwargs: dict,
    error: str,
) -> None:
    """Errors are shown on the form and the user can fix them."""
    aioclient_mock.get(MESSAGES_URL, **mock_kwargs)
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: API_KEY, CONF_SENDER: "MyBrand"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}

    aioclient_mock.clear_requests()
    aioclient_mock.get(MESSAGES_URL, json={"results": []})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: API_KEY, CONF_SENDER: "MyBrand"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_user_flow_bad_key_format(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """A key without the sk_ prefix is refused without a network call."""
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: "hello", CONF_SENDER: "MyBrand"}
    )
    assert result["errors"] == {"base": "invalid_key_format"}
    assert aioclient_mock.call_count == 0


@pytest.mark.parametrize("sender", ["TooLongSender1", "My Brand", "+1234567890123456", ""])
async def test_user_flow_bad_sender(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, sender: str
) -> None:
    """Senders outside the API's rules are refused."""
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: API_KEY, CONF_SENDER: sender}
    )
    assert result["errors"] == {CONF_SENDER: "invalid_sender"}
    assert aioclient_mock.call_count == 0


async def test_user_flow_live_key_title(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """A live key gets the plain title and a numeric sender is fine."""
    aioclient_mock.get(MESSAGES_URL, json={"results": []})
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: "sk_live_xyz", CONF_SENDER: "+971501234567"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "WAYVZ SMS"


async def test_user_flow_duplicate(
    hass: HomeAssistant, mock_entry: MockConfigEntry
) -> None:
    """The same key cannot be added twice."""
    mock_entry.add_to_hass(hass)
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: API_KEY, CONF_SENDER: "MyBrand"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_reauth(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, aioclient_mock: AiohttpClientMocker
) -> None:
    """A new key replaces the old one."""
    result = await loaded_entry.start_reauth_flow(hass)
    assert result["step_id"] == "reauth_confirm"

    aioclient_mock.clear_requests()
    aioclient_mock.get(MESSAGES_URL, status=401, json={"error": {"code": "UNAUTHORIZED", "message": "x"}})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: "sk_live_bad"}
    )
    assert result["errors"] == {"base": "invalid_auth"}

    aioclient_mock.clear_requests()
    aioclient_mock.get(MESSAGES_URL, json={"results": []})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: "sk_live_new"}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert loaded_entry.data[CONF_API_KEY] == "sk_live_new"
    assert loaded_entry.title == "WAYVZ SMS"


async def test_options_flow(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """Options set the sender and normalize recipients."""
    result = await hass.config_entries.options.async_init(loaded_entry.entry_id)
    assert result["step_id"] == "init"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_SENDER: "Home", CONF_RECIPIENTS: ["not a number"]},
    )
    assert result["errors"] == {CONF_RECIPIENTS: "invalid_number"}

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_SENDER: "Home",
            CONF_RECIPIENTS: ["+971 50 123 4567", "+971501234567", "0027821234567"],
        },
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert loaded_entry.options == {
        CONF_SENDER: "Home",
        CONF_RECIPIENTS: ["+971501234567", "0027821234567"],
    }
