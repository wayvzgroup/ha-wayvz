"""The wayvz.send_sms action."""

from __future__ import annotations

from typing import TYPE_CHECKING

import voluptuous as vol

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv

from .const import ATTR_SENDER, CONF_SENDER, DOMAIN
from .helpers import async_send

if TYPE_CHECKING:
    from . import WayvzConfigEntry

SERVICE_SEND_SMS = "send_sms"
ATTR_CONFIG_ENTRY_ID = "config_entry_id"
ATTR_TARGET = "target"
ATTR_MESSAGE = "message"

SEND_SMS_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
        vol.Required(ATTR_TARGET): vol.All(cv.ensure_list, [cv.string]),
        vol.Required(ATTR_MESSAGE): cv.string,
        vol.Optional(ATTR_SENDER): cv.string,
    }
)


def _get_entry(hass: HomeAssistant, entry_id: str | None) -> WayvzConfigEntry:
    """Find the loaded entry to send with."""
    if entry_id:
        entry = hass.config_entries.async_get_entry(entry_id)
        if entry is None or entry.domain != DOMAIN:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="entry_not_found",
                translation_placeholders={"entry_id": entry_id},
            )
        if entry.state is not ConfigEntryState.LOADED:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="entry_not_loaded",
                translation_placeholders={"entry_id": entry_id},
            )
        return entry

    loaded = [
        entry
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.state is ConfigEntryState.LOADED
    ]
    if len(loaded) == 1:
        return loaded[0]
    if not loaded:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="no_loaded_entry"
        )
    raise ServiceValidationError(
        translation_domain=DOMAIN, translation_key="entry_required"
    )


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the integration's actions."""

    async def _async_send_sms(call: ServiceCall) -> ServiceResponse:
        entry = _get_entry(hass, call.data.get(ATTR_CONFIG_ENTRY_ID))
        sender = call.data.get(ATTR_SENDER) or entry.options.get(CONF_SENDER, "")
        result = await async_send(
            entry.runtime_data, sender, call.data[ATTR_TARGET], call.data[ATTR_MESSAGE]
        )
        return result if call.return_response else None

    hass.services.async_register(
        DOMAIN,
        SERVICE_SEND_SMS,
        _async_send_sms,
        schema=SEND_SMS_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
