"""Client for any OpenAI-compatible chat completions API."""

import asyncio
from typing import Any

import httpx

Message = dict[str, Any]

RETRY_STATUSES = {429, 500, 502, 503}
RETRY_DELAYS = (2, 6)


class LLMError(Exception):
    """A provider failure whose message is safe to show to the user."""


class LLMClient:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._model = model
        self._http = httpx.AsyncClient(
            base_url=base_url.rstrip("/") + "/",
            headers={"Authorization": f"Bearer {api_key}"} if api_key else {},
            timeout=60,
            transport=transport,
        )

    async def complete(self, messages: list[Message], tools: list[dict[str, Any]]) -> Message:
        """Return the assistant message for the conversation."""
        body: dict[str, Any] = {"model": self._model, "messages": messages}
        if tools:
            body["tools"] = tools
        try:
            response = await self._post(body)
            response.raise_for_status()
            return response.json()["choices"][0]["message"]
        except httpx.HTTPStatusError as error:
            status = error.response.status_code
            hint = " Rate limit reached; wait a moment." if status == 429 else ""
            raise LLMError(f"The AI provider returned HTTP {status}.{hint}") from error
        except httpx.HTTPError as error:
            raise LLMError("Could not reach the AI provider.") from error
        except (ValueError, KeyError, IndexError, TypeError) as error:
            raise LLMError("The AI provider sent an unexpected reply.") from error

    async def _post(self, body: dict[str, Any]) -> httpx.Response:
        """Send a request, retrying briefly when the provider is busy."""
        for delay in RETRY_DELAYS:
            response = await self._http.post("chat/completions", json=body)
            if response.status_code not in RETRY_STATUSES:
                return response
            await asyncio.sleep(delay)
        return await self._http.post("chat/completions", json=body)
