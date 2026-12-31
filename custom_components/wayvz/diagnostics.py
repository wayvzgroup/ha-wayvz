"""Diagnostics for WAYVZ SMS."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_API_KEY
from homeassistant.core import HomeAssistant

from .const import CONF_RECIPIENTS, CONF_SENDER, LIVE_KEY_PREFIX, TEST_KEY_PREFIX

if TYPE_CHECKING:
    from . import WayvzConfigEntry

# The sender can be a phone number (up to 15 digits), often the user's own.
TO_REDACT = {CONF_API_KEY, CONF_RECIPIENTS, CONF_SENDER}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: WayvzConfigEntry
) -> dict[str, Any]:
    """Return diagnostics without the API key or phone numbers."""
    api_key: str = entry.data.get(CONF_API_KEY, "")
    if api_key.startswith(TEST_KEY_PREFIX):
        key_mode = "test"
    elif api_key.startswith(LIVE_KEY_PREFIX):
        key_mode = "live"
    else:
        key_mode = "unknown"
    return {
        "entry": async_redact_data(entry.as_dict(), TO_REDACT),
        "key_mode": key_mode,
        "recipient_count": len(entry.options.get(CONF_RECIPIENTS) or []),
    }
