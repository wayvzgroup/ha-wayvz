"""Small async client for the WAYVZ SMS and WhatsApp API."""

from __future__ import annotations

import asyncio
from typing import Any

import aiohttp

from .const import API_BASE_URL

REQUEST_TIMEOUT = 20


class WayvzError(Exception):
    """Base error for the WAYVZ client."""


class WayvzConnectionError(WayvzError):
    """The API could not be reached."""


class WayvzApiError(WayvzError):
    """The API answered with an error."""

    def __init__(self, status: int, code: str, message: str) -> None:
        """Store the HTTP status and the API error code and message."""
        super().__init__(f"{code}: {message}" if code else message)
        self.status = status
        self.code = code
        self.message = message


class WayvzAuthError(WayvzApiError):
    """The API key was missing, wrong or revoked."""


class WayvzClient:
    """Talks to https://api.wayvzgroup.com with a Bearer API key."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        api_key: str,
        base_url: str = API_BASE_URL,
    ) -> None:
        """Initialize the client with a shared aiohttp session."""
        self._session = session
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Accept": "application/json",
        }
        try:
            async with asyncio.timeout(REQUEST_TIMEOUT):
                response = await self._session.request(
                    method,
                    f"{self._base_url}{path}",
                    params=params,
                    json=json,
                    headers=headers,
                )
                status = response.status
                try:
                    data = await response.json(content_type=None)
                except ValueError:
                    data = None
        except (aiohttp.ClientError, TimeoutError) as err:
            raise WayvzConnectionError(str(err) or type(err).__name__) from err

        if status >= 400:
            code = ""
            message = f"HTTP {status}"
            if isinstance(data, dict) and isinstance(data.get("error"), dict):
                code = str(data["error"].get("code") or "")
                message = str(data["error"].get("message") or message)
            if status == 401:
                raise WayvzAuthError(status, code, message)
            raise WayvzApiError(status, code, message)

        return data if isinstance(data, dict) else {}

    async def async_validate_key(self) -> None:
        """Check the key with a read that sends nothing and costs nothing."""
        await self._request("GET", "/v1/messages", params={"limit": 1})

    async def async_send_sms(
        self, sender: str, numbers: list[str], text: str
    ) -> dict[str, Any]:
        """Send one text to one or more numbers and return the API response."""
        body = {
            "messages": [
                {
                    "sender": sender,
                    "destinations": [{"to": number} for number in numbers],
                    "content": {"text": text},
                }
            ]
        }
        return await self._request("POST", "/v1/messages", json=body)

    async def async_send_whatsapp(
        self, numbers: list[str], content: dict[str, Any], sender: str | None = None
    ) -> dict[str, Any]:
        """Send one WhatsApp message (template or text) to one or more numbers."""
        message: dict[str, Any] = {}
        if sender:
            message["sender"] = sender
        message["destinations"] = [{"to": number} for number in numbers]
        message["content"] = content
        return await self._request(
            "POST", "/v1/whatsapp/messages", json={"messages": [message]}
        )
