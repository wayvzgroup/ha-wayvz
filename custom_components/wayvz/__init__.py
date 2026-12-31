"""The WAYVZ SMS integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_API_KEY, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from .api import WayvzApiError, WayvzAuthError, WayvzClient, WayvzConnectionError
from .const import DOMAIN
from .services import async_setup_services

PLATFORMS: list[Platform] = [Platform.NOTIFY]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type WayvzConfigEntry = ConfigEntry[WayvzClient]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the wayvz.send_sms action."""
    async_setup_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: WayvzConfigEntry) -> bool:
    """Set up WAYVZ SMS from a config entry."""
    client = WayvzClient(async_get_clientsession(hass), entry.data[CONF_API_KEY])
    try:
        await client.async_validate_key()
    except WayvzAuthError as err:
        raise ConfigEntryAuthFailed(
            translation_domain=DOMAIN, translation_key="invalid_auth"
        ) from err
    except (WayvzConnectionError, WayvzApiError) as err:
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="cannot_connect",
            translation_placeholders={"error": str(err)},
        ) from err

    entry.runtime_data = client
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _async_update_listener(hass: HomeAssistant, entry: WayvzConfigEntry) -> None:
    """Reload when the options change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: WayvzConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
