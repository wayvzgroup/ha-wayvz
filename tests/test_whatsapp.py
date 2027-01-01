"""Tests for the wayvz.send_whatsapp_template and send_whatsapp_text actions."""

from __future__ import annotations

import pytest

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)

from custom_components.wayvz.const import DOMAIN

from .conftest import API_KEY, accepted

WHATSAPP_URL = "https://api.wayvzgroup.com/v1/whatsapp/messages"


def _posts(aioclient_mock: AiohttpClientMocker) -> list:
    return [call for call in aioclient_mock.mock_calls if call[0] == "POST"]


async def test_template_full_body(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, aioclient_mock: AiohttpClientMocker
) -> None:
    """Every template part is sent, in the shape the API expects."""
    aioclient_mock.post(WHATSAPP_URL, status=202, json=accepted(["+971501234567"]))
    response = await hass.services.async_call(
        DOMAIN,
        "send_whatsapp_template",
        {
            "target": "+971 50 123 4567",
            "template_name": "order_update",
            "language": "en",
            "body_values": ["Sara", "A-100"],
            "header_text": "Order A-100",
            "button_values": ["A-100"],
            "sender": "+971400000000",
        },
        blocking=True,
        return_response=True,
    )
    (call,) = _posts(aioclient_mock)
    _method, url, body, headers = call
    assert str(url) == WHATSAPP_URL
    assert headers["Authorization"] == f"Bearer {API_KEY}"
    assert body == {
        "messages": [
            {
                "sender": "+971400000000",
                "destinations": [{"to": "+971501234567"}],
                "content": {
                    "templateName": "order_update",
                    "language": "en",
                    "template": {
                        "body": ["Sara", "A-100"],
                        "header": {"text": "Order A-100"},
                        "buttons": [{"value": "A-100"}],
                    },
                },
            }
        ]
    }
    assert response["bulk_id"] == "bulk-1"
    assert response["messages"][0]["status"] == "PENDING"


async def test_template_minimal_omits_empty_parts(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, aioclient_mock: AiohttpClientMocker
) -> None:
    """Empty parts and the SMS default sender are left out."""
    aioclient_mock.post(WHATSAPP_URL, status=202, json=accepted(["+971501234567"]))
    await hass.services.async_call(
        DOMAIN,
        "send_whatsapp_template",
        {"target": "+971501234567", "template_name": "hello_world"},
        blocking=True,
    )
    body = _posts(aioclient_mock)[0][2]
    assert body == {
        "messages": [
            {
                "destinations": [{"to": "+971501234567"}],
                "content": {"templateName": "hello_world"},
            }
        ]
    }


async def test_template_media_header(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, aioclient_mock: AiohttpClientMocker
) -> None:
    """A header media link is sent as a link."""
    aioclient_mock.post(WHATSAPP_URL, status=202, json=accepted(["+971501234567"]))
    await hass.services.async_call(
        DOMAIN,
        "send_whatsapp_template",
        {
            "target": "+971501234567",
            "template_name": "receipt",
            "header_link": "https://example.com/r.pdf",
        },
        blocking=True,
    )
    content = _posts(aioclient_mock)[0][2]["messages"][0]["content"]
    assert content["template"] == {"header": {"link": "https://example.com/r.pdf"}}


@pytest.mark.parametrize(
    ("data", "key"),
    [
        ({"target": "+971501234567", "template_name": "Order Update"}, "invalid_template_name"),
        ({"target": "+971501234567", "template_name": "a", "language": "english!"}, "invalid_language"),
        (
            {
                "target": "+971501234567",
                "template_name": "a",
                "header_text": "x",
                "header_link": "https://example.com/a.png",
            },
            "header_conflict",
        ),
        ({"target": "+971501234567", "template_name": "a", "header_text": "x" * 61}, "header_text_too_long"),
        ({"target": "+971501234567", "template_name": "a", "header_link": "ftp://x/a.png"}, "invalid_header_link"),
        ({"target": "12ab", "template_name": "a"}, "invalid_number"),
    ],
)
async def test_template_validation(
    hass: HomeAssistant,
    loaded_entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
    data: dict,
    key: str,
) -> None:
    """Bad template input is refused before anything is sent."""
    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(DOMAIN, "send_whatsapp_template", data, blocking=True)
    assert err.value.translation_key == key
    assert not _posts(aioclient_mock)


async def test_text_sends(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, aioclient_mock: AiohttpClientMocker
) -> None:
    """A free-form text goes to the WhatsApp endpoint."""
    aioclient_mock.post(WHATSAPP_URL, status=202, json=accepted(["+971501234567"]))
    result = await hass.services.async_call(
        DOMAIN,
        "send_whatsapp_text",
        {"target": "+971501234567", "message": "Hello"},
        blocking=True,
    )
    assert result is None
    assert _posts(aioclient_mock)[0][2] == {
        "messages": [
            {"destinations": [{"to": "+971501234567"}], "content": {"text": "Hello"}}
        ]
    }


@pytest.mark.parametrize(
    ("data", "key"),
    [
        ({"target": "+971501234567", "message": "  "}, "empty_message"),
        ({"target": "+971501234567", "message": "x" * 4097}, "message_too_long"),
        ({"target": ",", "message": "hi"}, "no_recipients"),
    ],
)
async def test_text_validation(
    hass: HomeAssistant,
    loaded_entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
    data: dict,
    key: str,
) -> None:
    """Bad text input is refused before anything is sent."""
    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(DOMAIN, "send_whatsapp_text", data, blocking=True)
    assert err.value.translation_key == key
    assert not _posts(aioclient_mock)


async def test_text_partial_reject_logs(
    hass: HomeAssistant,
    loaded_entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A refused number is returned and logged, the rest still send."""
    aioclient_mock.post(
        WHATSAPP_URL,
        status=202,
        json=accepted(["+971501234567", "+15550000000"], rejected=("+15550000000",)),
    )
    response = await hass.services.async_call(
        DOMAIN,
        "send_whatsapp_text",
        {"target": ["+971501234567", "+15550000000"], "message": "hi"},
        blocking=True,
        return_response=True,
    )
    assert response["messages"][1]["status"] == "REJECTED"
    assert response["messages"][1]["error"] == "Not a valid number"
    assert "WAYVZ rejected the WhatsApp text to +15550000000" in caplog.text


async def test_template_all_rejected(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, aioclient_mock: AiohttpClientMocker
) -> None:
    """When every number is refused the action fails."""
    aioclient_mock.post(
        WHATSAPP_URL, status=202, json=accepted(["+15550000000"], rejected=("+15550000000",))
    )
    with pytest.raises(HomeAssistantError) as err:
        await hass.services.async_call(
            DOMAIN,
            "send_whatsapp_template",
            {"target": "+15550000000", "template_name": "a"},
            blocking=True,
        )
    assert err.value.translation_key == "all_rejected"


@pytest.mark.parametrize(
    ("mock_kwargs", "key"),
    [
        ({"status": 401, "json": {"error": {"code": "UNAUTHORIZED", "message": "x"}}}, "invalid_auth"),
        (
            {"status": 400, "json": {"error": {"code": "TEMPLATE_NOT_FOUND", "message": "No such template", "requestId": "r1"}}},
            "api_error",
        ),
        ({"exc": TimeoutError()}, "cannot_connect"),
    ],
)
async def test_whatsapp_api_errors(
    hass: HomeAssistant,
    loaded_entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
    mock_kwargs: dict,
    key: str,
) -> None:
    """API errors surface the same way as for SMS."""
    aioclient_mock.post(WHATSAPP_URL, **mock_kwargs)
    with pytest.raises(HomeAssistantError) as err:
        await hass.services.async_call(
            DOMAIN,
            "send_whatsapp_template",
            {"target": "+971501234567", "template_name": "a"},
            blocking=True,
        )
    assert err.value.translation_key == key
