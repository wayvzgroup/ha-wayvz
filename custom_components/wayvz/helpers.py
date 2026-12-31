"""Shared helpers for sending SMS through WAYVZ."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from .api import WayvzApiError, WayvzAuthError, WayvzClient, WayvzConnectionError
from .const import (
    DOMAIN,
    MAX_DESTINATIONS,
    MAX_TEXT_LENGTH,
    NUMBER_PATTERN,
    NUMBER_STRIP_PATTERN,
    SENDER_PATTERN,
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

    try:
        response = await client.async_send_sms(sender, destinations, text)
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
        _LOGGER.warning("WAYVZ rejected the SMS to %s: %s", item["to"], item["error"])

    return {"bulk_id": response.get("bulkId"), "messages": messages}
