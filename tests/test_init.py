"""Setup, unload and diagnostics tests."""

from __future__ import annotations

import aiohttp

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant

from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)

from custom_components.wayvz.diagnostics import async_get_config_entry_diagnostics

from .conftest import API_KEY, MESSAGES_URL


async def test_setup_and_unload(hass: HomeAssistant, loaded_entry: MockConfigEntry) -> None:
    """The entry loads, creates the notify entity and unloads."""
    assert loaded_entry.state is ConfigEntryState.LOADED
    assert hass.states.get("notify.wayvz_sms_sandbox_sms") is not None

    assert await hass.config_entries.async_unload(loaded_entry.entry_id)
    await hass.async_block_till_done()
    assert loaded_entry.state is ConfigEntryState.NOT_LOADED


async def test_setup_bad_key_starts_reauth(
    hass: HomeAssistant, mock_entry: MockConfigEntry, aioclient_mock: AiohttpClientMocker
) -> None:
    """A revoked key puts the entry into reauth."""
    aioclient_mock.get(MESSAGES_URL, status=401, json={"error": {"code": "UNAUTHORIZED", "message": "x"}})
    mock_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_entry.entry_id)
    await hass.async_block_till_done()
    assert mock_entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress()
    assert any(flow["context"]["source"] == "reauth" for flow in flows)


async def test_setup_offline_retries(
    hass: HomeAssistant, mock_entry: MockConfigEntry, aioclient_mock: AiohttpClientMocker
) -> None:
    """A network failure retries later."""
    aioclient_mock.get(MESSAGES_URL, exc=aiohttp.ClientError())
    mock_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_entry.entry_id)
    await hass.async_block_till_done()
    assert mock_entry.state is ConfigEntryState.SETUP_RETRY


async def test_diagnostics_redacts_key(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """The API key and phone numbers never appear in diagnostics."""
    diag = await async_get_config_entry_diagnostics(hass, loaded_entry)
    text = str(diag)
    assert API_KEY not in text
    assert "+971501234567" not in text
    assert diag["key_mode"] == "test"
    assert diag["recipient_count"] == 1
    assert diag["entry"]["data"]["api_key"] == "**REDACTED**"
    assert diag["entry"]["options"]["sender"] == "**REDACTED**"
    assert "MyBrand" not in text
