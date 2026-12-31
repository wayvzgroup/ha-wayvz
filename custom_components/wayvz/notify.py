"""Notify entity for WAYVZ SMS."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.notify import NotifyEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_RECIPIENTS, CONF_SENDER, DOMAIN
from .helpers import async_send

if TYPE_CHECKING:
    from . import WayvzConfigEntry

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WayvzConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the SMS notify entity."""
    async_add_entities([WayvzNotifyEntity(entry)])


class WayvzNotifyEntity(NotifyEntity):
    """Sends an SMS to the recipients set in the integration options."""

    _attr_has_entity_name = True
    _attr_translation_key = "sms"

    def __init__(self, entry: WayvzConfigEntry) -> None:
        """Initialize the entity."""
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_sms"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="WAYVZ Group",
            model="SMS API",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url="https://api.wayvzgroup.com/docs",
        )

    async def async_send_message(self, message: str, title: str | None = None) -> None:
        """Send the message, with the title on its own first line if given."""
        recipients = self._entry.options.get(CONF_RECIPIENTS) or []
        if not recipients:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="no_default_recipients"
            )
        text = f"{title}\n{message}" if title else message
        await async_send(
            self._entry.runtime_data,
            self._entry.options.get(CONF_SENDER, ""),
            recipients,
            text,
        )
