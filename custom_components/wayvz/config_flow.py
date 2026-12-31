"""Config flow for WAYVZ SMS."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_API_KEY
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import WayvzApiError, WayvzAuthError, WayvzClient, WayvzConnectionError
from .const import (
    CONF_RECIPIENTS,
    CONF_SENDER,
    DOCS_URL,
    DOMAIN,
    LIVE_KEY_PREFIX,
    SIGNUP_URL,
    TEST_KEY_PREFIX,
)
from .helpers import is_valid_sender, normalize_number, split_numbers

_LOGGER = logging.getLogger(__name__)

PASSWORD_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


def _user_schema(defaults: Mapping[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(
                CONF_API_KEY, default=defaults.get(CONF_API_KEY, vol.UNDEFINED)
            ): PASSWORD_SELECTOR,
            vol.Required(
                CONF_SENDER, default=defaults.get(CONF_SENDER, vol.UNDEFINED)
            ): str,
        }
    )


async def _async_check_key(hass: HomeAssistant, api_key: str) -> str | None:
    """Return an error key for the form, or None when the key works."""
    if not api_key.startswith((LIVE_KEY_PREFIX, TEST_KEY_PREFIX)):
        return "invalid_key_format"
    client = WayvzClient(async_get_clientsession(hass), api_key)
    try:
        await client.async_validate_key()
    except WayvzAuthError:
        return "invalid_auth"
    except WayvzConnectionError:
        return "cannot_connect"
    except WayvzApiError as err:
        if err.code == "IP_NOT_ALLOWED":
            return "ip_not_allowed"
        _LOGGER.warning("WAYVZ answered the key check with %s", err)
        return "unknown"
    except Exception:
        _LOGGER.exception("Unexpected error while checking the WAYVZ key")
        return "unknown"
    return None


def _title(api_key: str) -> str:
    return "WAYVZ SMS (sandbox)" if api_key.startswith(TEST_KEY_PREFIX) else "WAYVZ SMS"


class WayvzConfigFlow(ConfigFlow, domain=DOMAIN):
    """Ask for an API key and a default sender."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the first step."""
        errors: dict[str, str] = {}
        if user_input is not None:
            api_key = user_input[CONF_API_KEY].strip()
            sender = user_input[CONF_SENDER].strip()
            self._async_abort_entries_match({CONF_API_KEY: api_key})
            if not is_valid_sender(sender):
                errors[CONF_SENDER] = "invalid_sender"
            elif error := await _async_check_key(self.hass, api_key):
                errors["base"] = error
            else:
                return self.async_create_entry(
                    title=_title(api_key),
                    data={CONF_API_KEY: api_key},
                    options={CONF_SENDER: sender, CONF_RECIPIENTS: []},
                )

        return self.async_show_form(
            step_id="user",
            data_schema=_user_schema(user_input or {}),
            errors=errors,
            description_placeholders={"signup_url": SIGNUP_URL, "docs_url": DOCS_URL},
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Start reauthentication when the key stops working."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for a new key."""
        errors: dict[str, str] = {}
        if user_input is not None:
            api_key = user_input[CONF_API_KEY].strip()
            if error := await _async_check_key(self.hass, api_key):
                errors["base"] = error
            else:
                return self.async_update_reload_and_abort(
                    self._get_reauth_entry(),
                    title=_title(api_key),
                    data_updates={CONF_API_KEY: api_key},
                )
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_API_KEY): PASSWORD_SELECTOR}),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> WayvzOptionsFlow:
        """Return the options flow."""
        return WayvzOptionsFlow()


class WayvzOptionsFlow(OptionsFlow):
    """Change the default sender and the notify entity's recipients."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the options form."""
        errors: dict[str, str] = {}
        if user_input is not None:
            sender = user_input[CONF_SENDER].strip()
            raw = split_numbers(user_input.get(CONF_RECIPIENTS) or [])
            recipients: list[str] = []
            for value in raw:
                number = normalize_number(value)
                if number is None:
                    errors[CONF_RECIPIENTS] = "invalid_number"
                    break
                if number not in recipients:
                    recipients.append(number)
            if not is_valid_sender(sender):
                errors[CONF_SENDER] = "invalid_sender"
            if not errors:
                return self.async_create_entry(
                    data={CONF_SENDER: sender, CONF_RECIPIENTS: recipients}
                )

        current = user_input or self.config_entry.options
        schema = vol.Schema(
            {
                vol.Required(CONF_SENDER, default=current.get(CONF_SENDER, "")): str,
                vol.Optional(
                    CONF_RECIPIENTS, default=list(current.get(CONF_RECIPIENTS) or [])
                ): TextSelector(
                    TextSelectorConfig(type=TextSelectorType.TEL, multiple=True)
                ),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)
