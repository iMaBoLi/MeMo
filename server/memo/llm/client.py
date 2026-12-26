"""Client for any OpenAI-compatible chat completions API."""

from typing import Any

import httpx

Message = dict[str, Any]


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
        body = {"model": self._model, "messages": messages, "tools": tools}
        try:
            response = await self._http.post("chat/completions", json=body)
            response.raise_for_status()
            return response.json()["choices"][0]["message"]
        except httpx.HTTPStatusError as error:
            status = error.response.status_code
            raise LLMError(f"The AI provider returned HTTP {status}.") from error
        except httpx.HTTPError as error:
            raise LLMError("Could not reach the AI provider.") from error
        except (ValueError, KeyError, IndexError, TypeError) as error:
            raise LLMError("The AI provider sent an unexpected reply.") from error
