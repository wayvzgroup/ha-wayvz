"""Shared fixtures for WAYVZ SMS tests."""

from __future__ import annotations

import pytest

from homeassistant.const import CONF_API_KEY
from homeassistant.core import HomeAssistant

from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)

from custom_components.wayvz.const import CONF_RECIPIENTS, CONF_SENDER, DOMAIN

API_KEY = "sk_test_abc123"
MESSAGES_URL = "https://api.wayvzgroup.com/v1/messages"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Let Home Assistant load the integration from custom_components."""
    return


def accepted(numbers: list[str], rejected: tuple[str, ...] = ()) -> dict:
    """Build a 202 body like the API's."""
    messages = []
    for i, number in enumerate(numbers):
        if number in rejected:
            status = {"groupId": 5, "groupName": "REJECTED", "name": "REJECTED_DESTINATION"}
            error = {"code": "INVALID_DESTINATION", "description": "Not a valid number", "permanent": True}
        else:
            status = {"groupId": 1, "groupName": "PENDING", "name": "PENDING_ACCEPTED"}
            error = None
        messages.append(
            {
                "messageId": f"m{i}",
                "to": number,
                "status": status,
                "error": error,
                "smsCount": 1,
                "encoding": "GSM7",
            }
        )
    return {"bulkId": "bulk-1", "messages": messages}


@pytest.fixture
def mock_entry() -> MockConfigEntry:
    """A config entry with one notify recipient."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="WAYVZ SMS (sandbox)",
        data={CONF_API_KEY: API_KEY},
        options={CONF_SENDER: "MyBrand", CONF_RECIPIENTS: ["+971501234567"]},
    )


@pytest.fixture
async def loaded_entry(
    hass: HomeAssistant,
    mock_entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
) -> MockConfigEntry:
    """Set up the integration with a working key."""
    aioclient_mock.get(MESSAGES_URL, json={"results": [], "nextCursor": None})
    mock_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_entry.entry_id)
    await hass.async_block_till_done()
    return mock_entry
