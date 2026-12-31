"""Tests for the notify entity and the wayvz.send_sms action."""

from __future__ import annotations

import pytest

from homeassistant.components.notify import (
    ATTR_MESSAGE,
    ATTR_TITLE,
    DOMAIN as NOTIFY_DOMAIN,
    SERVICE_SEND_MESSAGE,
)
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)

from custom_components.wayvz.const import CONF_RECIPIENTS, CONF_SENDER, DOMAIN

from .conftest import API_KEY, MESSAGES_URL, accepted

ENTITY_ID = "notify.wayvz_sms_sandbox_sms"


def _posts(aioclient_mock: AiohttpClientMocker) -> list:
    return [call for call in aioclient_mock.mock_calls if call[0] == "POST"]


async def test_notify_entity_sends(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, aioclient_mock: AiohttpClientMocker
) -> None:
    """The notify entity texts the configured recipients with the title first."""
    aioclient_mock.post(MESSAGES_URL, status=202, json=accepted(["+971501234567"]))
    await hass.services.async_call(
        NOTIFY_DOMAIN,
        SERVICE_SEND_MESSAGE,
        {ATTR_ENTITY_ID: ENTITY_ID, ATTR_MESSAGE: "Door open", ATTR_TITLE: "Alert"},
        blocking=True,
    )
    (call,) = _posts(aioclient_mock)
    _method, _url, body, headers = call
    assert headers["Authorization"] == f"Bearer {API_KEY}"
    assert body == {
        "messages": [
            {
                "sender": "MyBrand",
                "destinations": [{"to": "+971501234567"}],
                "content": {"text": "Alert\nDoor open"},
            }
        ]
    }
    state = hass.states.get(ENTITY_ID)
    assert state.state != "unknown"


async def test_notify_entity_without_recipients(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, aioclient_mock: AiohttpClientMocker
) -> None:
    """Without recipients the entity explains what to do."""
    hass.config_entries.async_update_entry(
        loaded_entry, options={CONF_SENDER: "MyBrand", CONF_RECIPIENTS: []}
    )
    await hass.async_block_till_done()
    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(
            NOTIFY_DOMAIN,
            SERVICE_SEND_MESSAGE,
            {ATTR_ENTITY_ID: ENTITY_ID, ATTR_MESSAGE: "hi"},
            blocking=True,
        )
    assert err.value.translation_key == "no_default_recipients"
    assert not _posts(aioclient_mock)


async def test_send_sms_action(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, aioclient_mock: AiohttpClientMocker
) -> None:
    """The action sends to the given numbers with the sender override."""
    aioclient_mock.post(
        MESSAGES_URL, status=202, json=accepted(["+971501234567", "0027821234567"])
    )
    response = await hass.services.async_call(
        DOMAIN,
        "send_sms",
        {
            "target": ["+971 50 123 4567", "0027821234567, +971501234567"],
            "message": "Hello",
            "sender": "MyHome",
        },
        blocking=True,
        return_response=True,
    )
    (call,) = _posts(aioclient_mock)
    body = call[2]
    assert body["messages"][0]["sender"] == "MyHome"
    assert body["messages"][0]["destinations"] == [
        {"to": "+971501234567"},
        {"to": "0027821234567"},
    ]
    assert response["bulk_id"] == "bulk-1"
    assert [m["status"] for m in response["messages"]] == ["PENDING", "PENDING"]


async def test_send_sms_uses_default_sender(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, aioclient_mock: AiohttpClientMocker
) -> None:
    """Without a sender the default from the options is used."""
    aioclient_mock.post(MESSAGES_URL, status=202, json=accepted(["+971501234567"]))
    result = await hass.services.async_call(
        DOMAIN,
        "send_sms",
        {"target": "+971501234567", "message": "Hi", "config_entry_id": loaded_entry.entry_id},
        blocking=True,
    )
    assert result is None
    assert _posts(aioclient_mock)[0][2]["messages"][0]["sender"] == "MyBrand"


@pytest.mark.parametrize(
    ("data", "key"),
    [
        ({"target": "12ab", "message": "hi"}, "invalid_number"),
        ({"target": "+971501234567", "message": "hi", "sender": "Way Too Long Name"}, "invalid_sender"),
        ({"target": "+971501234567", "message": "   "}, "empty_message"),
        ({"target": "+971501234567", "message": "x" * 1601}, "message_too_long"),
        ({"target": ",", "message": "hi"}, "no_recipients"),
        ({"target": "+971501234567", "message": "hi", "config_entry_id": "nope"}, "entry_not_found"),
    ],
)
async def test_send_sms_validation(
    hass: HomeAssistant,
    loaded_entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
    data: dict,
    key: str,
) -> None:
    """Bad input is refused before anything is sent."""
    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(DOMAIN, "send_sms", data, blocking=True)
    assert err.value.translation_key == key
    assert not _posts(aioclient_mock)


async def test_send_sms_partial_reject(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, aioclient_mock: AiohttpClientMocker
) -> None:
    """Some rejected numbers do not fail the action."""
    aioclient_mock.post(
        MESSAGES_URL,
        status=202,
        json=accepted(["+971501234567", "+15550000000"], rejected=("+15550000000",)),
    )
    response = await hass.services.async_call(
        DOMAIN,
        "send_sms",
        {"target": ["+971501234567", "+15550000000"], "message": "hi"},
        blocking=True,
        return_response=True,
    )
    assert response["messages"][1]["status"] == "REJECTED"
    assert response["messages"][1]["error"] == "Not a valid number"


async def test_send_sms_all_rejected(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, aioclient_mock: AiohttpClientMocker
) -> None:
    """When every number is rejected the action fails."""
    aioclient_mock.post(
        MESSAGES_URL, status=202, json=accepted(["+15550000000"], rejected=("+15550000000",))
    )
    with pytest.raises(HomeAssistantError) as err:
        await hass.services.async_call(
            DOMAIN, "send_sms", {"target": "+15550000000", "message": "hi"}, blocking=True
        )
    assert err.value.translation_key == "all_rejected"


@pytest.mark.parametrize(
    ("mock_kwargs", "key"),
    [
        ({"status": 401, "json": {"error": {"code": "UNAUTHORIZED", "message": "x"}}}, "invalid_auth"),
        ({"status": 402, "json": {"error": {"code": "INSUFFICIENT_BALANCE", "message": "Top up"}}}, "api_error"),
        ({"exc": TimeoutError()}, "cannot_connect"),
    ],
)
async def test_send_sms_api_errors(
    hass: HomeAssistant,
    loaded_entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
    mock_kwargs: dict,
    key: str,
) -> None:
    """API errors surface as a clear Home Assistant error."""
    aioclient_mock.post(MESSAGES_URL, **mock_kwargs)
    with pytest.raises(HomeAssistantError) as err:
        await hass.services.async_call(
            DOMAIN, "send_sms", {"target": "+971501234567", "message": "hi"}, blocking=True
        )
    assert err.value.translation_key == key


async def test_send_sms_needs_entry_choice(
    hass: HomeAssistant,
    loaded_entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """With two accounts the action asks which one to use."""
    second = MockConfigEntry(
        domain=DOMAIN,
        title="WAYVZ SMS",
        data={"api_key": "sk_live_two"},
        options={CONF_SENDER: "Two", CONF_RECIPIENTS: []},
    )
    second.add_to_hass(hass)
    assert await hass.config_entries.async_setup(second.entry_id)
    await hass.async_block_till_done()
    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(
            DOMAIN, "send_sms", {"target": "+971501234567", "message": "hi"}, blocking=True
        )
    assert err.value.translation_key == "entry_required"
