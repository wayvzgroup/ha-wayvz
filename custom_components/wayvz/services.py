"""The wayvz.send_sms, send_whatsapp_template and send_whatsapp_text actions."""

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
from .helpers import (
    async_send,
    async_send_whatsapp_template,
    async_send_whatsapp_text,
)

if TYPE_CHECKING:
    from . import WayvzConfigEntry

SERVICE_SEND_SMS = "send_sms"
SERVICE_SEND_WHATSAPP_TEMPLATE = "send_whatsapp_template"
SERVICE_SEND_WHATSAPP_TEXT = "send_whatsapp_text"
ATTR_CONFIG_ENTRY_ID = "config_entry_id"
ATTR_TARGET = "target"
ATTR_MESSAGE = "message"
ATTR_TEMPLATE_NAME = "template_name"
ATTR_LANGUAGE = "language"
ATTR_BODY_VALUES = "body_values"
ATTR_HEADER_TEXT = "header_text"
ATTR_HEADER_LINK = "header_link"
ATTR_BUTTON_VALUES = "button_values"

SEND_SMS_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
        vol.Required(ATTR_TARGET): vol.All(cv.ensure_list, [cv.string]),
        vol.Required(ATTR_MESSAGE): cv.string,
        vol.Optional(ATTR_SENDER): cv.string,
    }
)

SEND_WHATSAPP_TEMPLATE_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
        vol.Required(ATTR_TARGET): vol.All(cv.ensure_list, [cv.string]),
        vol.Required(ATTR_TEMPLATE_NAME): cv.string,
        vol.Optional(ATTR_LANGUAGE): cv.string,
        vol.Optional(ATTR_BODY_VALUES): vol.All(cv.ensure_list, [cv.string]),
        vol.Optional(ATTR_HEADER_TEXT): cv.string,
        vol.Optional(ATTR_HEADER_LINK): cv.string,
        vol.Optional(ATTR_BUTTON_VALUES): vol.All(cv.ensure_list, [cv.string]),
        vol.Optional(ATTR_SENDER): cv.string,
    }
)

SEND_WHATSAPP_TEXT_SCHEMA = vol.Schema(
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

    async def _async_send_whatsapp_template(call: ServiceCall) -> ServiceResponse:
        entry = _get_entry(hass, call.data.get(ATTR_CONFIG_ENTRY_ID))
        result = await async_send_whatsapp_template(
            entry.runtime_data,
            call.data[ATTR_TARGET],
            call.data[ATTR_TEMPLATE_NAME],
            language=call.data.get(ATTR_LANGUAGE),
            body=call.data.get(ATTR_BODY_VALUES),
            header_text=call.data.get(ATTR_HEADER_TEXT),
            header_link=call.data.get(ATTR_HEADER_LINK),
            buttons=call.data.get(ATTR_BUTTON_VALUES),
            sender=call.data.get(ATTR_SENDER),
        )
        return result if call.return_response else None

    async def _async_send_whatsapp_text(call: ServiceCall) -> ServiceResponse:
        entry = _get_entry(hass, call.data.get(ATTR_CONFIG_ENTRY_ID))
        result = await async_send_whatsapp_text(
            entry.runtime_data,
            call.data[ATTR_TARGET],
            call.data[ATTR_MESSAGE],
            sender=call.data.get(ATTR_SENDER),
        )
        return result if call.return_response else None

    hass.services.async_register(
        DOMAIN,
        SERVICE_SEND_WHATSAPP_TEMPLATE,
        _async_send_whatsapp_template,
        schema=SEND_WHATSAPP_TEMPLATE_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SEND_WHATSAPP_TEXT,
        _async_send_whatsapp_text,
        schema=SEND_WHATSAPP_TEXT_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
