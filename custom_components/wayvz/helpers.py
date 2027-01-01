"""Shared helpers for sending SMS and WhatsApp messages through WAYVZ."""

from __future__ import annotations

import logging
from collections.abc import Awaitable
from typing import Any

from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from .api import WayvzApiError, WayvzAuthError, WayvzClient, WayvzConnectionError
from .const import (
    DOMAIN,
    MAX_DESTINATIONS,
    MAX_TEMPLATE_HEADER_TEXT_LENGTH,
    MAX_TEXT_LENGTH,
    MAX_WHATSAPP_TEXT_LENGTH,
    NUMBER_PATTERN,
    NUMBER_STRIP_PATTERN,
    SENDER_PATTERN,
    TEMPLATE_LANGUAGE_PATTERN,
    TEMPLATE_NAME_PATTERN,
)

_LOGGER = logging.getLogger(__name__)


def normalize_number(value: str) -> str | None:
    """Return the number without spaces and separators, or None if invalid."""
    number = NUMBER_STRIP_PATTERN.sub("", str(value))
    return number if NUMBER_PATTERN.match(number) else None


def split_numbers(values: list[str] | str) -> list[str]:
    """Accept a list, or a comma or newline separated string, of numbers."""
    if isinstance(values, str):
        values = [values]
    result: list[str] = []
    for value in values:
        for part in str(value).replace("\n", ",").split(","):
            if part.strip():
                result.append(part.strip())
    return result


def is_valid_sender(sender: str) -> bool:
    """Up to 11 letters or digits, or a number of up to 15 digits."""
    return bool(SENDER_PATTERN.match(sender))


def validate_numbers(values: list[str] | str) -> list[str]:
    """Normalize the numbers, dropping duplicates, or raise a validation error."""
    numbers: list[str] = []
    for raw in split_numbers(values):
        number = normalize_number(raw)
        if number is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="invalid_number",
                translation_placeholders={"number": raw},
            )
        if number not in numbers:
            numbers.append(number)
    if not numbers:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="no_recipients"
        )
    if len(numbers) > MAX_DESTINATIONS:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="too_many_recipients",
            translation_placeholders={"max": str(MAX_DESTINATIONS)},
        )
    return numbers


async def async_send(
    client: WayvzClient, sender: str, numbers: list[str] | str, text: str
) -> dict[str, Any]:
    """Validate input, send, and turn the API answer into a short summary."""
    if not is_valid_sender(sender):
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="invalid_sender",
            translation_placeholders={"sender": sender},
        )
    if not text or not text.strip():
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="empty_message"
        )
    if len(text) > MAX_TEXT_LENGTH:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="message_too_long",
            translation_placeholders={"max": str(MAX_TEXT_LENGTH)},
        )
    destinations = validate_numbers(numbers)
    return await _async_call(
        client.async_send_sms(sender, destinations, text), channel="SMS"
    )


async def _async_call(
    request: Awaitable[dict[str, Any]], channel: str
) -> dict[str, Any]:
    """Run a send request and turn the API answer into a short summary."""
    try:
        response = await request
    except WayvzAuthError as err:
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="invalid_auth"
        ) from err
    except WayvzConnectionError as err:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="cannot_connect",
            translation_placeholders={"error": str(err)},
        ) from err
    except WayvzApiError as err:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="api_error",
            translation_placeholders={"error": str(err)},
        ) from err

    messages: list[dict[str, Any]] = []
    for item in response.get("messages") or []:
        status = item.get("status") or {}
        error = item.get("error") or {}
        messages.append(
            {
                "to": item.get("to"),
                "message_id": item.get("messageId"),
                "status": status.get("groupName"),
                "status_detail": status.get("name"),
                "error": error.get("description") or error.get("code"),
            }
        )

    rejected = [m for m in messages if m["status"] == "REJECTED"]
    if messages and len(rejected) == len(messages):
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="all_rejected",
            translation_placeholders={"error": str(rejected[0]["error"] or "")},
        )
    for item in rejected:
        _LOGGER.warning(
            "WAYVZ rejected the %s to %s: %s", channel, item["to"], item["error"]
        )

    return {"bulk_id": response.get("bulkId"), "messages": messages}


def _clean_sender(sender: str | None) -> str | None:
    """A WhatsApp sender is optional; blank means the account default."""
    if sender is None:
        return None
    return str(sender).strip() or None


def _clean_values(values: list[Any] | None) -> list[str]:
    """Turn a list of template values into strings, keeping their order."""
    if not values:
        return []
    return [str(value) for value in values]


async def async_send_whatsapp_template(
    client: WayvzClient,
    numbers: list[str] | str,
    template_name: str,
    *,
    language: str | None = None,
    body: list[Any] | None = None,
    header_text: str | None = None,
    header_link: str | None = None,
    buttons: list[Any] | None = None,
    sender: str | None = None,
) -> dict[str, Any]:
    """Validate and send an approved WhatsApp template."""
    name = str(template_name or "").strip()
    if not TEMPLATE_NAME_PATTERN.match(name):
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="invalid_template_name",
            translation_placeholders={"name": name},
        )
    lang = str(language or "").strip()
    if lang and not TEMPLATE_LANGUAGE_PATTERN.match(lang):
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="invalid_language",
            translation_placeholders={"language": lang},
        )
    header_text = str(header_text or "").strip()
    header_link = str(header_link or "").strip()
    if header_text and header_link:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="header_conflict"
        )
    if len(header_text) > MAX_TEMPLATE_HEADER_TEXT_LENGTH:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="header_text_too_long",
            translation_placeholders={"max": str(MAX_TEMPLATE_HEADER_TEXT_LENGTH)},
        )
    if header_link and not header_link.lower().startswith(("https://", "http://")):
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="invalid_header_link",
            translation_placeholders={"link": header_link},
        )
    destinations = validate_numbers(numbers)

    template: dict[str, Any] = {}
    body_values = _clean_values(body)
    if body_values:
        template["body"] = body_values
    if header_text:
        template["header"] = {"text": header_text}
    elif header_link:
        template["header"] = {"link": header_link}
    button_values = _clean_values(buttons)
    if button_values:
        template["buttons"] = [{"value": value} for value in button_values]

    content: dict[str, Any] = {"templateName": name}
    if lang:
        content["language"] = lang
    if template:
        content["template"] = template

    return await _async_call(
        client.async_send_whatsapp(destinations, content, _clean_sender(sender)),
        channel="WhatsApp template",
    )


async def async_send_whatsapp_text(
    client: WayvzClient,
    numbers: list[str] | str,
    text: str,
    *,
    sender: str | None = None,
) -> dict[str, Any]:
    """Validate and send a free-form WhatsApp text.

    WhatsApp only delivers free-form text to people who wrote to the business
    in the last 24 hours. Others are refused; use a template for them.
    """
    if not text or not text.strip():
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="empty_message"
        )
    if len(text) > MAX_WHATSAPP_TEXT_LENGTH:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="message_too_long",
            translation_placeholders={"max": str(MAX_WHATSAPP_TEXT_LENGTH)},
        )
    destinations = validate_numbers(numbers)
    return await _async_call(
        client.async_send_whatsapp(destinations, {"text": text}, _clean_sender(sender)),
        channel="WhatsApp text",
    )
