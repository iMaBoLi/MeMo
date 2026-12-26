"""One connected phone: queue commands, relay confirmations, stop on request."""

import asyncio
import contextlib
import logging
import uuid
from typing import Any

from fastapi import WebSocket, WebSocketDisconnect

from memo.api.auth import DeviceStore
from memo.core.agent import Agent
from memo.core.audit import AuditLog
from memo.llm.client import LLMClient, LLMError
from memo.tools.base import Args, Risk, Tool, ToolError
from memo.tools.memory import Memory

log = logging.getLogger(__name__)

MAX_QUEUED = 5
MAX_TEXT = 2000
MAX_AUDIO = 2_000_000  # base64 characters, about 45 seconds of 16 kHz mono
LANGUAGES = {"fa-IR": "Persian", "en-US": "English"}
CONFIRM_SECONDS = 60
# Buttons on the phone that run a tool directly, with no AI request and so no delay.
# Only harmless tools may appear here, because they are not confirmed.
QUICK_ACTIONS: dict[str, tuple[str, Args]] = {
    "mute": ("media_control", {"action": "mute"}),
    "previous": ("media_control", {"action": "previous"}),
    "play_pause": ("media_control", {"action": "play_pause"}),
    "next": ("media_control", {"action": "next"}),
    "volume_30": ("set_volume", {"percent": 30}),
    "volume_70": ("set_volume", {"percent": 70}),
    "lock": ("lock_screen", {}),
}


class Session:
    def __init__(
        self,
        socket: WebSocket,
        token: str,
        store: DeviceStore,
        llm: LLMClient,
        tools: dict[str, Tool],
        audit: AuditLog,
        memory: Memory | None = None,
    ) -> None:
        self._socket = socket
        self._token = token
        self._store = store
        # Each item is (text, None) for a typed command or (recording, language) for audio.
        self._queue: asyncio.Queue[tuple[str, str | None]] = asyncio.Queue(MAX_QUEUED)
        self._llm = llm
        self._tools = tools
        self._audit = audit
        self._quick: set[asyncio.Task[None]] = set()
        self._pending: dict[str, asyncio.Future[bool]] = {}
        self._current: asyncio.Task[None] | None = None
        self._device = device = store.verify(token) or "unknown"
        facts = memory.facts if memory else list
        self._agent = Agent(llm, tools, audit, device, self._confirm, self._notify, facts)

    async def _send(self, kind: str, **data: Any) -> None:
        await self._socket.send_json({"type": kind, **data})

    async def _confirm(self, tool: str, args: Args, risk: Risk) -> bool:
        request = uuid.uuid4().hex
        answer: asyncio.Future[bool] = asyncio.get_running_loop().create_future()
        self._pending[request] = answer
        try:
            await self._send("confirm", id=request, tool=tool, args=args, risk=risk.name.lower())
            return await asyncio.wait_for(answer, CONFIRM_SECONDS)
        except TimeoutError:
            return False
        finally:
            self._pending.pop(request, None)
            # The phone may already be gone.
            with contextlib.suppress(Exception):
                await self._send("confirm_closed", id=request)

    async def _notify(self, tool: str, args: Args) -> None:
        await self._send("action", tool=tool, args=args)

    async def _work(self) -> None:
        while True:
            item = await self._queue.get()
            self._current = asyncio.create_task(self._handle(*item))
            # wait() does not raise if the command is cancelled by Stop.
            await asyncio.wait([self._current])

    async def _handle(self, text: str, language: str | None) -> None:
        try:
            if language:
                text = (await self._llm.transcribe(text, language))[:MAX_TEXT]
                if not text:
                    await self._send("idle")
                    return
                await self._send("transcript", text=text)
            await self._send("reply", text=await self._agent.handle(text))
        except LLMError as error:
            await self._send("error", text=str(error))
        except WebSocketDisconnect:
            pass
        except Exception:
            log.exception("Command failed")
            await self._send("error", text="Something went wrong. Check the server log.")

    def _stop(self) -> None:
        while not self._queue.empty():
            self._queue.get_nowait()
        if self._current:
            self._current.cancel()

    async def run(self) -> None:
        worker = asyncio.create_task(self._work())
        try:
            while True:
                message = await self._socket.receive_json()
                if self._store.verify(self._token) is None:
                    await self._socket.close(code=4401)
                    return
                if not isinstance(message, dict):
                    continue
                await self._receive(message)
        except (WebSocketDisconnect, ValueError):
            pass
        finally:
            self._stop()
            worker.cancel()

    async def _run_quick(self, name: str) -> None:
        action = QUICK_ACTIONS.get(name)
        tool = self._tools.get(action[0]) if action else None
        if not action or not tool or tool.risk_for(action[1]) != Risk.LOW:
            await self._send("error", text="That action is not available.")
            return
        try:
            result = await tool.run(tool.validate(action[1]))
        except ToolError as error:
            self._audit.record(self._device, tool.name, action[1], "failed")
            await self._send("error", text=str(error))
        except Exception:
            log.exception("Quick action %s failed", name)
            await self._send("error", text="Something went wrong. Check the server log.")
        else:
            self._audit.record(self._device, tool.name, action[1], "ok")
            await self._send("done", text=result)

    async def _enqueue(self, text: str, language: str | None) -> None:
        try:
            self._queue.put_nowait((text, language))
        except asyncio.QueueFull:
            await self._send("error", text="Too many commands are waiting.")

    async def _receive(self, message: dict[str, Any]) -> None:
        kind = message.get("type")
        if kind == "command":
            text = str(message.get("text", "")).strip()[:MAX_TEXT]
            if text:
                await self._enqueue(text, None)
        elif kind == "quick":
            task = asyncio.create_task(self._run_quick(str(message.get("name"))))
            self._quick.add(task)
            task.add_done_callback(self._quick.discard)
        elif kind == "audio":
            data = str(message.get("data", ""))
            # "UklGR" is "RIFF", the start of every WAV file, in base64.
            if len(data) > MAX_AUDIO or not data.startswith("UklGR"):
                await self._send("error", text="The recording was not accepted.")
            else:
                await self._enqueue(data, LANGUAGES.get(str(message.get("language")), "Persian"))
        elif kind == "confirm_reply":
            answer = self._pending.get(str(message.get("id")))
            if answer and not answer.done():
                answer.set_result(message.get("approved") is True)
        elif kind == "stop":
            self._stop()
            await self._send("stopped")
